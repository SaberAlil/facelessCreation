"""Export package: MP4, cover, SRT, platform drafts, sources/licenses, metadata, review."""

from __future__ import annotations

import csv
import shutil
from urllib.parse import quote, urlsplit, urlunsplit
from pathlib import Path

from . import compliance
from .config import Settings
from .jobs import JobPaths
from .schemas import AssetManifest, JobInput, Research, Script, VoiceTiming
from .util import atomic_write_text, sha256_file, utcnow, write_json

DISCLOSURE = (
    "Before posting (delete this part):\n"
    "- Add #ad / paid-partnership disclosure if this post contains affiliate links or "
    "sponsorship.\n"
)


def source_url(value: str) -> str:
    """Plain HTTPS/HTTP URL, preserving escapes and URL structure."""
    raw = value.strip().replace("\\(", "(").replace("\\)", ")")
    try:
        parts = urlsplit(raw)
        if parts.scheme not in ("https", "http") or not parts.hostname or parts.username or parts.password:
            return ""
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return ""
        import re
        def encode(v: str, safe: str) -> str:
            return quote(re.sub(r"%(?![0-9A-Fa-f]{2})", "%25", v), safe=safe + "%")
        return urlunsplit((parts.scheme, parts.netloc,
                           encode(parts.path, "/:@!def _credits(*+,;=-._~"),
                           encode(parts.query, "/?:@!def _credits(*+,;=-._~"),
                           encode(parts.fragment, "/?:@!def _credits(*+,;=-._~")))
    except ValueError:
        return ""


def source_lines(sources, limit: int = 3000) -> str:
    entries = []
    for source in sources:
        url = source_url(str(source.url)) if source.url else ""
        if not url:
            continue
        entry = " ".join(source.title.split()) + "\n" + url
        if len("\n\n".join(entries + [entry])) <= limit:
            entries.append(entry)
    return "\n\n".join(entries)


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


def _platform_text(title: str, body: str, tags: list[str], credits: list[str],
                   label: dict | None = None, disclaimers: list[str] | None = None) -> str:
    parts = [title.strip(), "", body.strip()]
    if disclaimers:
        parts += ["", " ".join(disclaimers)]
    if credits:
        parts += ["", "Credits: " + "; ".join(credits)]
    if tags:
        parts += ["", " ".join(tags)]
    parts += ["", "---", DISCLOSURE.rstrip("\n")]
    if label:
        parts.append(f"- AI label: {label['label'].upper()} ({'; '.join(label['why'])})")
        if label["label"] != "not needed":
            parts.append(f"  {label['how']}")
    return "\n".join(p for p in parts if p is not None).strip() + "\n"


def build_export(s: Settings, paths: JobPaths, job: JobInput, script: Script,
                 research: Research, manifest: AssetManifest, timing: VoiceTiming,
                 validation: dict, approvals: list[dict], stage_runs: list[dict],
                 render_details: dict) -> dict:
    out = paths.export_dir
    tmp = out.with_name(".export.partial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    base = f"{job.id}"
    shutil.copy2(paths.final, tmp / f"{base}.mp4")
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
    if research.sources:  # source-bearing description
        yt_body += "\n\nSources:\n" + source_lines(research.sources)
    if s.fivew.tiktok_url:  # cross-link: YouTube → TikTok
        yt_body += f"\n\nMore on TikTok: {s.fivew.tiktok_url}"
    atomic_write_text(tmp / "youtube.txt", _platform_text(
        f"TITLE: {yt_title[:100]}", yt_body, tags[:5], credits,
        labels["youtube"], disclaimers))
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
        if s.fivew.youtube_url:  # cross-link: TikTok → YouTube (long deep dives there)
            tt_body += f"\n\nFull deep dives on YouTube: {s.fivew.youtube_url}"
        atomic_write_text(tmp / "tiktok.txt", _platform_text(
            "", tt_body, tags, credits, labels["tiktok"], disclaimers))
        atomic_write_text(tmp / "instagram.txt", _platform_text(
            "", p.instagram_caption or script.hook, tags, credits, labels["instagram"],
            disclaimers))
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
        files[f.name] = {"sha256": sha256_file(f), "bytes": f.stat().st_size}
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
