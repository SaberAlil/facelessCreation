"""Export package: MP4, cover, SRT, platform drafts, sources/licenses, metadata, review."""

from __future__ import annotations

import csv
import re
import shutil
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from . import compliance
from .config import Settings
from .jobs import JobPaths
from .schemas import AssetManifest, JobInput, Research, Script, VoiceTiming
from .util import atomic_write_text, sha256_file, utcnow, write_json

DISCLOSURE = (
    "- Add #ad / paid-partnership disclosure if this post contains affiliate links or "
    "sponsorship.\n"
)
# Platform field limits (checked 2026-12; YouTube counts the description in bytes and
# refuses "<" and ">"). Configurable values would only ever be lower than these.
YOUTUBE_TITLE_MAX = 100
YOUTUBE_DESCRIPTION_MAX_BYTES = 5000
CAPTION_MAX = 2200  # TikTok and Instagram captions (conservative common limit)

_PATH_SAFE = "/:@!$&'*+,;=-._~"
_QUERY_SAFE = "/?:@!$&'*+,;=-._~"


def source_url(value: str) -> str:
    """A plain, clickable http(s) URL for a description, or "" when unsafe/invalid.

    Markdown is removed (``[title](url)``, ``<url>``, ``\\(``), unsafe characters are
    percent-encoded ("(" → "%28") while valid existing escapes, the query and the fragment
    are kept (no double encoding). Credentials, control characters and other schemes
    (javascript:, data:, file:) are refused."""
    raw = value.strip()
    m = re.fullmatch(r"\[[^\]]*\]\((.+)\)", raw)
    if m:
        raw = m.group(1).strip()
    raw = raw.strip("<>").replace("\\", "")
    if not raw or any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in raw):
        return ""
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() not in ("http", "https") or not parts.hostname or \
                parts.username or parts.password:
            return ""
    except ValueError:
        return ""

    def enc(v: str, safe: str) -> str:
        v = re.sub(r"%(?![0-9A-Fa-f]{2})", "%25", v)  # a lone % becomes %25
        return quote(v, safe=safe + "%")

    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), enc(parts.path, _PATH_SAFE),
                       enc(parts.query, _QUERY_SAFE), enc(parts.fragment, _QUERY_SAFE)))


def source_lines(sources, max_bytes: int = 3000) -> tuple[str, int]:
    """Sources as "title" + newline + URL entries, never cut inside an entry. Returns the
    text and how many sources did not fit (they stay listed in sources.json)."""
    entries: list[str] = []
    left = 0
    for src in sources:
        url = source_url(str(src.url)) if src.url else ""
        if not url:
            continue
        title = " ".join(re.sub(r"[<>\\*_`\[\]]", "", src.title).split())[:150]
        entry = f"{title}\n{url}"
        if len("\n\n".join([*entries, entry]).encode()) > max_bytes:
            left += 1
            continue
        entries.append(entry)
    return "\n\n".join(entries), left


def _youtube_clean(text: str) -> str:
    """No Markdown links (YouTube shows them literally) and no "<"/">" (refused)."""
    text = re.sub(r"\[([^\]]+)\]\((https?://[^()\s]+(?:\([^()\s]*\)[^()\s]*)*)\)",
                  lambda m: f"{m.group(1)}: {source_url(m.group(2)) or m.group(2)}", text)
    return text.replace("<", "‹").replace(">", "›")


def fit_description(blocks: list[str], max_bytes: int = YOUTUBE_DESCRIPTION_MAX_BYTES
                    ) -> str:
    """Join description blocks in priority order; a block that would pass the limit is
    left out whole (never cut mid-sentence or mid-URL)."""
    out: list[str] = []
    for b in blocks:
        b = b.strip()
        if b and len("\n\n".join([*out, b]).encode()) <= max_bytes:
            out.append(b)
    return "\n\n".join(out) + "\n"


def _credits(manifest: AssetManifest) -> list[str]:
    lines = []
    seen = set()
    for a in manifest.scenes + ([manifest.music] if manifest.music else []):
        if a.provider == "procedural":
            continue
        text = a.attribution or (f"{a.creator} ({a.license})" if a.creator else "")
        if text and text not in seen:
            seen.add(text)
            lines.append(text)
    return lines


def _caption(body: str, tags: list[str], credits: list[str],
             disclaimers: list[str] | None, max_chars: int = CAPTION_MAX) -> str:
    """Publishable caption text only (no operator instructions)."""
    blocks = [body.strip(), " ".join(disclaimers or []),
              ("Credits: " + "; ".join(credits)) if credits else "", " ".join(tags)]
    out: list[str] = []
    for blk in blocks:
        if blk and len("\n\n".join([*out, blk])) <= max_chars:
            out.append(blk)
    return "\n\n".join(out) + "\n"


def upload_checklist(labels: dict, platforms: list[str], extra: list[str]) -> str:
    """Operator instructions, kept out of the text you paste on the platforms."""
    lines = ["Upload checklist (do not paste this text on the platforms)", "",
             DISCLOSURE.rstrip("\n")]
    for k in platforms:
        lab = labels.get(k)
        if lab:
            lines.append(f"- {k.capitalize()} AI label: {lab['label'].upper()} "
                         f"({'; '.join(lab['why'])})")
            if lab["label"] != "not needed":
                lines.append(f"  {lab['how']}")
    lines += [f"- {x}" for x in extra]
    return "\n".join(lines) + "\n"


def build_export(s: Settings, paths: JobPaths, job: JobInput, script: Script,
                 research: Research, manifest: AssetManifest, timing: VoiceTiming,
                 validation: dict, approvals: list[dict], stage_runs: list[dict],
                 render_details: dict) -> dict:
    out = paths.export_dir
    tmp = out.with_name(".export.partial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    base = f"{job.id}"
    # one canonical master (render/final.mp4): the export holds a relative read-only link,
    # not a second copy (V2 §9.6). Re-rendering replaces final.mp4 atomically and changes
    # its hash, which invalidates the final approval and this export.
    import os
    os.symlink(os.path.join("..", paths.render_dir.name, paths.final.name), tmp / f"{base}.mp4")
    shutil.copy2(paths.render_dir / "cover.png", tmp / f"{base}-cover.png")
    import json as _json
    lang = _json.loads(paths.captions_json.read_text(encoding="utf-8")).get("language", "en")
    shutil.copy2(paths.srt, tmp / f"{base}.{lang}.srt")  # subtitles (burned in unless "none")
    en_srt = paths.captions_dir / "captions.en.srt"
    if lang != "en" and en_srt.is_file():
        shutil.copy2(en_srt, tmp / f"{base}.en.srt")

    p = script.platform
    tags = list(dict.fromkeys(p.hashtags + s.channel.default_hashtags))[:12]
    credits = _credits(manifest)
    labels = compliance.ai_labels(manifest, synthetic_voice=timing.provider != "user")
    disclaimers = [compliance.DISCLAIMERS[a]
                   for a in compliance.sensitive_topics(script.title, script.narration)]
    yt_title = p.youtube_title or script.title
    yt_body = p.youtube_description or script.hook
    plan_file = paths.root / "scene_plan.json"
    if plan_file.is_file() and s.render.width > s.render.height:
        # long video: chapters from the measured narration timing
        from .scene_plan import chapter_lines, validate_plan, with_timing
        chapters = chapter_lines(with_timing(validate_plan(_json.loads(
            plan_file.read_text(encoding="utf-8"))), timing, s.render.fps))
        if chapters:
            yt_body = f"{yt_body}\n\nChapters:\n" + "\n".join(chapters)
    notes: list[str] = []
    src_text, left = source_lines(research.sources) if research.sources else ("", 0)
    if left:
        notes.append(f"{left} more source(s) did not fit the description: see sources.json")
    blocks = [yt_body]
    if src_text:  # source-bearing description: title line, URL line
        blocks.append("Sources:\n" + src_text)
    if disclaimers:
        blocks.append(" ".join(disclaimers))
    if credits:
        blocks.append("Credits: " + "; ".join(credits))
    if s.fivew.tiktok_url:  # cross-link: YouTube → TikTok
        blocks.append(f"More on TikTok: {s.fivew.tiktok_url}")
    blocks.append(" ".join(tags[:5]))
    from .titles import candidates as title_candidates
    extra = (job.calendar_ref or {}).get("extra") or {}
    titles = title_candidates(job.topic, script.title, yt_title, str(extra.get("Subject", "")),
                              "long" if s.render.width > s.render.height else "short")
    from .titles import load as load_titles
    own = load_titles(paths.root)  # ranked titles (titles.generate), with the owner's choice
    titles = own or titles
    write_json(tmp / "titles.json", titles)  # variants kept for future A/B comparison
    yt_title = titles["selected"] or yt_title
    atomic_write_text(tmp / "youtube-title.txt", _youtube_clean(yt_title)[:YOUTUBE_TITLE_MAX]
                      + "\n")
    atomic_write_text(tmp / "youtube.txt", fit_description([_youtube_clean(b) for b in blocks]))
    thumbs = paths.root / "thumbnails"
    # 5WKnow thumbnails: the chosen ones and every candidate (also when none was chosen)
    for name in ("thumbnail.jpg", "thumbnail-vertical.jpg"):
        if (thumbs / name).is_file():
            shutil.copy2(thumbs / name, tmp / f"{base}-{name}")
    for alt in sorted(thumbs.glob("thumb-*.jpg")):
        shutil.copy2(alt, tmp / f"{base}-{alt.name}")
    if s.render.width > s.render.height:
        if not (tmp / f"{base}-thumbnail.jpg").is_file():
            # long horizontal video without generated thumbnails: one from the cover
            from .util import run
            run(["ffmpeg", "-hide_banner", "-y", "-nostdin", "-i", str(paths.render_dir /
                 "cover.png"), "-vf", "scale=1280:720", "-q:v", "3", "-frames:v", "1",
                 "-update", "1", str(tmp / f"{base}-thumbnail.jpg")], timeout=60)
    else:
        tt_body = p.tiktok_caption or script.hook
        if own and own["selected"].lower() not in tt_body.lower():
            tt_body = f"{own['selected']}\n\n{tt_body}"
        if s.fivew.youtube_url:  # cross-link: TikTok → YouTube (long deep dives there)
            tt_body += f"\n\nFull deep dives on YouTube: {s.fivew.youtube_url}"
        atomic_write_text(tmp / "tiktok.txt", _caption(tt_body, tags[:5], credits, disclaimers))
        atomic_write_text(tmp / "instagram.txt", _caption(
            p.instagram_caption or script.hook, tags[:5], credits, disclaimers))
        notes.append("TikTok and Instagram do not make links in captions clickable")
    platforms = ["youtube"] if s.render.width > s.render.height else \
        ["youtube", "tiktok", "instagram"]
    atomic_write_text(tmp / "UPLOAD-CHECKLIST.txt", upload_checklist(labels, platforms, notes))
    atomic_write_text(tmp / "AI-LABELS.txt", compliance.labels_text(labels))

    sources = {
        "research_sources": [x.model_dump(mode="json", exclude={"excerpt"})
                             for x in research.sources],
        "claims": [c.model_dump() for c in script.claims],
        "assets": [a.model_dump(mode="json") for a in manifest.scenes],
        "music": manifest.music.model_dump(mode="json") if manifest.music else None,
        "narration": {"provider": timing.provider, "model": timing.model,
                      "voice": timing.voice,
                      "license": "Apache-2.0 (Kokoro-82M weights and voices)"
                      if timing.provider == "kokoro" else "see provider"},
        "fonts": [{"name": "DejaVu Sans Bold", "license": "Bitstream Vera / DejaVu (free, "
                   "commercial use allowed)"}],
    }
    write_json(tmp / "sources.json", sources)
    files = {}
    for f in sorted(tmp.iterdir()):
        files[f.name] = {"sha256": sha256_file(f), "bytes": f.stat().st_size,
                         **({"link_to": "render/final.mp4"} if f.is_symlink() else {})}
    metadata = {
        "job": job.model_dump(), "title": script.title, "exported": utcnow(),
        "channel": s.channel.name, "duration_s": validation.get("duration"),
        "render": {k: render_details.get(k) for k in ("encoder", "encoder_reason",
                                                       "fallbacks", "width", "height", "fps",
                                                       "loudness")},
        "validation": validation, "files": files,
        "stages": [{k: r.get(k) for k in ("stage", "status", "started", "duration_s",
                                          "device", "peak_rss_mib", "peak_children_rss_mib",
                                          "peak_vram_used_mib", "fallbacks")}
                   for r in stage_runs],
        "script_provider": script.provider,
        "ai_labels": labels, "disclaimers": disclaimers,
    }
    write_json(tmp / "metadata.json", metadata)
    write_json(tmp / "review.json", {"approvals": approvals, "exported": utcnow(),
                                     "publish": "manual; no automatic upload"})
    shutil.rmtree(out, ignore_errors=True)
    tmp.replace(out)
    return {"dir": str(out), "files": sorted(f.name for f in out.iterdir())}


TRACKING_COLUMNS = [
    "job_id", "day", "date", "topic", "title", "state", "exported", "duration_s",
    "youtube_url", "tiktok_url", "instagram_url", "publish_date", "views_7d",
    "avg_watch_time_s", "completion_rate", "shares", "saves", "subscribers_gained",
    "affiliate_revenue", "notes",
]
MANUAL_COLUMNS = TRACKING_COLUMNS[8:]


def write_tracking_csv(path: Path, rows: list[dict]) -> int:
    """Write the tracking sheet, keeping manually entered columns from an existing file."""
    previous: dict[str, dict] = {}
    if path.is_file():
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                previous[r.get("job_id", "")] = r
    out_rows = []
    for r in rows:
        prev = previous.pop(r["job_id"], {})
        merged = {c: r.get(c, "") for c in TRACKING_COLUMNS}
        for c in MANUAL_COLUMNS:
            merged[c] = prev.get(c, "")
        out_rows.append(merged)
    out_rows += [{c: p.get(c, "") for c in TRACKING_COLUMNS} for p in previous.values()]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.partial")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=TRACKING_COLUMNS)
        w.writeheader()
        w.writerows(out_rows)
    tmp.replace(path)
    return len(out_rows)
