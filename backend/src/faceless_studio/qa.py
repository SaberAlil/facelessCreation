"""Machine-readable QA manifest per video (master prompt V2 §9.9, §23).

Every check has a ``level`` — ``hard`` (blocks publication), ``warn`` (listed, does not
block) or ``review`` (a human must look) — and a ``status`` — ``pass``, ``fail`` or
``not_run``. A check that could not be performed is ``not_run``, never ``pass``; a
mandatory check that did not run needs human review. Overall:
``blocked`` (any hard failure) → ``needs_review`` → ``pass``.
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .util import read_json, run, utcnow, write_json

BLACK_MIN_S = 1.0    # black frames longer than this are an error
FREEZE_MIN_S = 8.0   # a still picture longer than this is suspicious (intentional holds
                     # are shorter: scenes animate in and change every few seconds)
SILENCE_MIN_S = 2.5  # narration pauses longer than this


class Manifest:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def add(self, group: str, name: str, level: str, ok: bool | None, detail: str = "") -> None:
        status = "not_run" if ok is None else "pass" if ok else "fail"
        self.checks.append({"group": group, "name": name, "level": level, "status": status,
                            "detail": detail})

    def result(self) -> dict[str, Any]:
        hard = [c for c in self.checks if c["level"] == "hard" and c["status"] == "fail"]
        review = [c for c in self.checks if (c["level"] == "review" and c["status"] != "pass")
                  or (c["level"] == "hard" and c["status"] == "not_run")]
        warn = [c for c in self.checks if c["level"] == "warn" and c["status"] == "fail"]
        overall = "blocked" if hard else "needs_review" if review else "pass"
        return {"overall": overall, "created": utcnow(), "hard_failures": len(hard),
                "review_items": len(review), "warnings": len(warn), "checks": self.checks}


def _ffmpeg_filter(path: Path, vf: str | None = None, af: str | None = None,
                   timeout: int = 900) -> str:
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-i", str(path)]
    if vf:
        cmd += ["-vf", vf, "-an"]
    if af:
        cmd += ["-af", af, "-vn"]
    cmd += ["-f", "null", "-"]
    return run(cmd, timeout=timeout, check=False).stderr


def black_segments(path: Path) -> list[float]:
    err = _ffmpeg_filter(path, vf=f"blackdetect=d={BLACK_MIN_S}:pix_th=0.10")
    return [float(x) for x in re.findall(r"black_duration:\s*([\d.]+)", err)]


def _segments(err: str, kind: str, min_s: float) -> list[float]:
    """Durations of FFmpeg detector segments. A segment still open at the end of the file
    (a picture frozen until the end, trailing silence) has a start but no duration line:
    it is measured up to the file's duration."""
    durs = [float(x) for x in re.findall(rf"{kind}_duration:\s*([\d.]+)", err)]
    starts = [float(x) for x in re.findall(rf"{kind}_start:\s*([\d.]+)", err)]
    if len(starts) > len(durs):
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
        if m:
            total = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            tail = total - starts[-1]
            if tail >= min_s:
                durs.append(round(tail, 3))
    return durs


def frozen_segments(path: Path) -> list[float]:
    err = _ffmpeg_filter(path, vf=f"freezedetect=n=-60dB:d={FREEZE_MIN_S}")
    return _segments(err, "freeze", FREEZE_MIN_S)


def silent_segments(path: Path) -> list[float]:
    err = _ffmpeg_filter(path, af=f"silencedetect=n=-45dB:d={SILENCE_MIN_S}")
    return _segments(err, "silence", SILENCE_MIN_S)


_TS = re.compile(r"^(\d+):(\d{2})(?::(\d{2}))?\s")


def chapter_problems(lines: list[str]) -> list[str]:
    """YouTube chapters: first 0:00, at least 3, ascending, ≥ 10 s apart."""
    times = []
    for ln in lines:
        m = _TS.match(ln)
        if m:
            a, b, c = m.groups()
            times.append(int(a) * 3600 + int(b) * 60 + int(c) if c else int(a) * 60 + int(b))
    if not times:
        return ["no chapters"]
    out = []
    if times[0] != 0:
        out.append("first chapter must start at 0:00")
    if len(times) < 3:
        out.append("fewer than 3 chapters")
    if any(b - a < 10 for a, b in zip(times, times[1:], strict=False)):
        out.append("chapters closer than 10 s or not ascending")
    return out


def packaging_checks(m: Manifest, export_dir: Path, long_video: bool) -> None:
    from .export import CAPTION_MAX, YOUTUBE_DESCRIPTION_MAX_BYTES, YOUTUBE_TITLE_MAX, source_url
    g = "packaging"
    if not export_dir.is_dir():
        m.add(g, "export package exists", "hard", None, "not exported yet")
        return
    yt = export_dir / "youtube.txt"
    title = export_dir / "youtube-title.txt"
    if not yt.is_file() or not title.is_file():
        m.add(g, "YouTube title and description", "hard", False, "missing")
    else:
        text = yt.read_text(encoding="utf-8")
        t = title.read_text(encoding="utf-8").strip()
        m.add(g, "YouTube title length", "hard", 0 < len(t) <= YOUTUBE_TITLE_MAX,
              f"{len(t)} characters")
        m.add(g, "YouTube description length", "hard",
              len(text.encode()) <= YOUTUBE_DESCRIPTION_MAX_BYTES, f"{len(text.encode())} bytes")
        m.add(g, "no Markdown or angle brackets", "hard",
              "](" not in text and "<" not in text and ">" not in text, "")
        urls = re.findall(r"https?://\S+", text)
        bad = [u for u in urls if source_url(u) != u]
        m.add(g, "source URLs are plain and correctly encoded", "hard", not bad,
              ", ".join(bad[:3]) or f"{len(urls)} URLs")
        m.add(g, "no operator instructions in publishable text", "hard",
              "Before posting" not in text and "AI label" not in text, "")
        if long_video:
            ch = [ln for ln in text.splitlines() if _TS.match(ln)]
            probs = chapter_problems(ch)
            m.add(g, "chapters valid", "hard", not probs, "; ".join(probs) or f"{len(ch)}")
    if not long_video:
        for name in ("tiktok.txt", "instagram.txt"):
            f = export_dir / name
            ok = f.is_file() and len(f.read_text(encoding="utf-8")) <= CAPTION_MAX
            m.add(g, f"{name} present and within {CAPTION_MAX} characters", "hard", ok, "")
    for name, level in (("UPLOAD-CHECKLIST.txt", "hard"), ("AI-LABELS.txt", "hard"),
                        ("sources.json", "hard"), ("metadata.json", "hard")):
        m.add(g, f"{name} present", level, (export_dir / name).is_file(), "")
    srts = list(export_dir.glob("*.srt"))
    if srts:
        from .subtitles import parse_srt
        try:
            caps = parse_srt(srts[0].read_text(encoding="utf-8"))
            ok = bool(caps) and all(c.end > c.start for c in caps) and all(
                b.start >= a.start for a, b in zip(caps, caps[1:], strict=False))
            m.add(g, "caption file valid (SRT)", "hard", ok, f"{len(caps)} captions")
        except Exception as e:  # noqa: BLE001
            m.add(g, "caption file valid (SRT)", "hard", False, str(e)[:200])
    else:
        m.add(g, "caption file valid (SRT)", "hard", False, "no SRT in the package")


def build(pl: Any, job_id: str, deep: bool = True) -> dict[str, Any]:
    """QA manifest of one job; written to <job>/qa.json. ``deep`` runs the slow FFmpeg
    frame/audio scans on the final render (black/frozen frames, long silences)."""
    from .research import research_problems
    from .scene_plan import validate_plan
    from .topics import validate_question
    p = pl.paths(job_id)
    m = Manifest()
    long_video = pl.shape(job_id) == "long"
    job = pl.studio.job_input(job_id)
    extra = (job.calendar_ref or {}).get("extra") or {}
    tid = pl.topic_id(job_id)

    # ---------------------------------------------------------- editorial
    g = "editorial"
    sc = pl.script(job_id)
    m.add(g, "script exists", "hard", sc is not None, "")
    if tid:
        try:
            validate_question(job.topic, str(extra.get("W", "")).upper())
            m.add(g, "valid question for its category", "hard", True, job.topic)
        except Exception as e:  # noqa: BLE001
            m.add(g, "valid question for its category", "hard", False, str(e))
        ev = pl.evidence_state(job_id)
        m.add(g, "evidence verified for the current script", "hard",
              ev["status"] in ("verified", "accepted") if ev["status"] != "missing" else None,
              ev["status"] + (": " + "; ".join(ev["problems"][:2]) if ev["problems"] else ""))
        if ev["status"] == "accepted":
            m.add(g, "owner accepted evidence problems", "warn", False,
                  "check the acceptance note before publishing")
    if sc is not None:
        m.add(g, "material claims listed", "hard", bool(sc.claims), f"{len(sc.claims)} claims")
        m.add(g, "script approved (unchanged since)", "hard", pl.approval_valid(job_id, "script"),
              "")
    rp = research_problems(pl.research(job_id)) if p.research.is_file() else ["no research"]
    m.add(g, "research complete", "warn", not rp, "; ".join(rp[:3]))
    m.add(g, "semantic fact check by a human", "review",
          None if not tid else (pl.evidence_state(job_id)["status"] == "accepted" or None),
          "automatic checks are lexical; a human confirms meaning before publishing")

    # ------------------------------------------------------------- visual
    g = "visual"
    plan_f = p.root / "scene_plan.json"
    if plan_f.is_file():
        try:
            plan = validate_plan(read_json(plan_f))
            m.add(g, "scene plan schema valid", "hard", True, f"{len(plan.scenes)} scenes")
            types = [s.type for s in plan.scenes]
            top = max(set(types), key=types.count)
            share = types.count(top) / len(types)
            m.add(g, "scene variety", "warn", share <= 0.6,
                  f"{top} is {share:.0%} of the scenes")
            run3 = any(types[i] == types[i + 1] == types[i + 2] == types[i + 3]
                       for i in range(len(types) - 3))
            m.add(g, "no long runs of one scene type", "warn", not run3, "")
        except Exception as e:  # noqa: BLE001
            m.add(g, "scene plan schema valid", "hard", False, str(e)[:300])
    man = pl.manifest(job_id)
    if man is not None:
        missing = [a.scene_id for a in man.scenes if not a.graphic and
                   not (a.path and (p.root / a.path).is_file())]
        m.add(g, "every scene has its graphic or file", "hard", not missing,
              ", ".join(missing[:5]) or f"{len(man.scenes)} scenes")
        m.add(g, "asset rights confirmed and approved", "hard",
              pl.approval_valid(job_id, "assets"), "")
    else:
        m.add(g, "every scene has its graphic or file", "hard", None, "no assets yet")
    m.add(g, "caption/logo/safe-area layout", "warn", None,
          "layout zones are enforced by the renderer; no pixel-level collision scan yet")

    # -------------------------------------------------------------- audio
    g = "audio"
    vt = pl.timing(job_id)
    m.add(g, "production narration (not demo audio)", "hard",
          bool(vt and not vt.demo) if vt else None, vt.provider if vt else "no narration")
    tr = pl.captions(job_id)
    if tr is not None:
        approx = tr.approximate or (tr.divergence_ratio is not None and
                                    tr.divergence_ratio < pl.s.subtitles.divergence_ratio_warn)
        m.add(g, "captions aligned to the audio (or reviewed)", "review",
              (not approx) or tr.reviewed,
              "approximate timing" if tr.approximate else
              f"divergence ratio {tr.divergence_ratio}")
    else:
        m.add(g, "captions aligned to the audio (or reviewed)", "review", None, "no captions")

    # --------------------------------------------------------- technical
    g = "technical"
    val = read_json(p.validation) if p.validation.is_file() else None
    if val:
        for c in val.get("checks", []):
            m.add(g, c["name"], "hard" if c.get("required") else "warn", c["ok"], c["detail"])
        m.add(g, "render current", "hard", pl.stage_fresh(job_id, "render"), "")
    else:
        m.add(g, "final render validated", "hard", None, "not rendered yet")
    if deep and p.final.is_file():
        try:
            with ThreadPoolExecutor(3) as pool:  # three passes over the file, side by side
                f_black = pool.submit(black_segments, p.final)
                f_frozen = pool.submit(frozen_segments, p.final)
                f_silent = pool.submit(silent_segments, p.final)
                blacks, frozen, silent = f_black.result(), f_frozen.result(), f_silent.result()
            m.add("visual", "no black frames", "hard", not blacks,
                  f"{len(blacks)} black segment(s) ≥ {BLACK_MIN_S}s" if blacks else "none")
            m.add("visual", "no frozen picture", "warn", not frozen,
                  f"{len(frozen)} still segment(s) ≥ {FREEZE_MIN_S}s" if frozen else "none")
            m.add("audio", "no long silences", "warn", not silent,
                  f"{len(silent)} silence(s) ≥ {SILENCE_MIN_S}s" if silent else "none")
        except Exception as e:  # noqa: BLE001
            for name in ("no black frames", "no frozen picture", "no long silences"):
                m.add("visual" if name != "no long silences" else "audio", name,
                      "hard" if name == "no black frames" else "warn", None, str(e)[:200])
    elif p.final.is_file():
        m.add("visual", "no black frames", "hard", None, "deep scan not run")

    # --------------------------------------------------------- packaging
    thumbs = p.root / "thumbnails" / "thumbnails.json"
    if thumbs.is_file():
        rep = json.loads(thumbs.read_text(encoding="utf-8"))
        valid_h = [c for c in rep.get("candidates", []) if c["valid"] and
                   c["file"].endswith("-h.jpg")]
        m.add("packaging", "valid thumbnail chosen", "hard" if long_video else "warn",
              bool(rep.get("chosen")), rep.get("chosen") or "none passed QA")
        if long_video:
            m.add("packaging", "at least 3 horizontal candidates generated", "warn",
                  len([c for c in rep.get("candidates", []) if c["file"].endswith("-h.jpg")])
                  >= 3, f"{len(valid_h)} valid")
        m.add("packaging", "vertical cover chosen", "warn", bool(rep.get("chosen_vertical")), "")
    else:
        m.add("packaging", "valid thumbnail chosen", "hard" if long_video else "warn", None,
              "no thumbnails generated")
    packaging_checks(m, p.export_dir, long_video)
    out = m.result()
    out["job_id"] = job_id
    out["deep"] = deep
    write_json(p.root / "qa.json", out)
    return out


def load(pl: Any, job_id: str) -> dict[str, Any] | None:
    f = pl.paths(job_id).root / "qa.json"
    return read_json(f) if f.is_file() else None
