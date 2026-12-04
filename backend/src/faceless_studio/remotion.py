"""Remotion renderer: smooth zoom/pan, transitions and animated captions.

Python computes the whole plan (scene and shot timing from the real narration, every
zoom/pan path, transitions, caption word timing); the Remotion project in ``video/`` only
draws it. Remotion renders the picture track; FFmpeg then adds the normalised audio
without re-encoding the video, so voice, loudness and validation are unchanged.

Remotion's licence: free for individuals and companies with up to 3 employees (see
LICENSES.md).
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from pathlib import Path

from . import media
from .config import Settings
from .schemas import Caption, SceneAsset, Word
from .util import ProviderUnavailable, ToolFailed, tmp_path_for, utcnow, write_json

log = logging.getLogger("faceless")

MAX_PREP_SCALE = 1.6  # prepared pictures keep at most 1.6x the pixels the frame needs


def ass_to_css(colour: str) -> str:
    """ASS colour (&HAABBGGRR) as CSS #RRGGBB."""
    h = colour.strip().lstrip("&Hh").rstrip("&").rjust(8, "0")[-6:]
    return f"#{h[4:6]}{h[2:4]}{h[0:2]}".lower()


def cover_scale(w: int, h: int, W: int, H: int) -> float:
    """How much a w x h picture is enlarged to cover the W x H frame (>1 = upscaled)."""
    return max(W / w, H / h)


def max_zoom(w: int, h: int, W: int, H: int, max_upscale: float) -> float:
    """Deepest zoom that keeps the picture enlarged at most ``max_upscale`` times (at least
    a slight push, at most 1.5x)."""
    return round(min(1.5, max(1.04, max_upscale / cover_scale(w, h, W, H))), 3)


def motion(idx: int, k: int, kind: str, w: int, h: int, W: int, H: int,
           max_upscale: float) -> dict:
    """Zoom/pan path of shot ``k`` of scene ``idx`` (see video/src/types.ts: Motion).

    Shot 0 is the wide view: landscape pictures pan across their width (so more of the
    photo is seen than a centre crop shows), others zoom slowly in or out. Shots 1 and 2
    are close-ups (upper middle, then lower middle), as deep as the resolution allows.
    """
    if kind == "video":
        return {"z0": 1.0, "z1": 1.06, "x0": 0.5, "x1": 0.5, "y0": 0.5, "y1": 0.5}
    zmax = max_zoom(w, h, W, H, max_upscale)
    s = cover_scale(w, h, W, H)
    wide = (w * s) / W > 1.15  # the picture is wider than the frame: room to pan
    flip = idx % 2 == 1
    if k == 0:
        if wide:
            a, b = (0.8, 0.2) if flip else (0.2, 0.8)
            z = min(1.04, zmax)
            return {"z0": 1.0, "z1": z, "x0": a, "x1": b, "y0": 0.5, "y1": 0.5}
        z = min(1.12, zmax)
        z0, z1 = (z, 1.0) if flip else (1.0, z)
        return {"z0": z0, "z1": z1, "x0": 0.5, "x1": 0.5, "y0": 0.45, "y1": 0.4}
    if k == 1:
        z = min(1.35, zmax)
        return {"z0": z, "z1": min(z + 0.06, zmax + 0.02), "x0": 0.5, "x1": 0.5,
                "y0": 0.35, "y1": 0.3}
    z = min(1.3, zmax)
    return {"z0": z, "z1": z, "x0": 0.3, "x1": 0.7, "y0": 0.65, "y1": 0.65}


def caption_events(caps: list[Caption], words: list[Word] | None, fps: int,
                   highlight: bool = True) -> list[dict]:
    """Captions as frames: each line's words with the frame where each is spoken."""
    from .subtitles import _word_starts
    out = []
    for c in caps:
        lines = [ln.split() for ln in c.text.split("\n") if ln.split()]
        n = sum(len(ln) for ln in lines)
        if not n:
            continue
        starts = _word_starts(c, n, words) if highlight else [c.start] * n
        k, rows = 0, []
        for ln in lines:
            row = []
            for tok in ln:
                row.append({"text": tok, "from": round(starts[k] * fps)})
                k += 1
            rows.append(row)
        f0, f1 = round(c.start * fps), round(c.end * fps)
        if f1 > f0:
            out.append({"from": f0, "to": f1, "lines": rows})
    return out


def build_plan(s: Settings, scenes: list[tuple[SceneAsset, Path, int, int, int]],
               frames: list[int], total: int, captions: list[dict], shot_plans: list[list],
               video_frames: list[int], look: dict | None = None,
               badges: list[str] | None = None, watermark: str | None = None) -> dict:
    """The props for the Remotion composition. ``scenes``: (asset, public path, width,
    height, index) per scene; ``shot_plans``: render.shot_plan() per scene; ``look``:
    compliance.LOOKS entry (transitions, caption accent, capitals) for this video;
    ``watermark``: public path of the channel logo (None = no logo)."""
    r, sub = s.render, s.subtitles
    look = look or {}
    W, H = r.width, r.height
    out_scenes, start = [], 0
    for (asset, rel, w, h, i), n, shots, vf in zip(scenes, frames, shot_plans, video_frames,
                                                   strict=True):
        kind = "graphic" if asset.graphic else "video" if asset.kind == "video" else "image"
        rel_from, plan_shots = 0, []
        for k, (sn, _m) in enumerate(shots):
            plan_shots.append({"from": rel_from, "frames": sn, "punch": k > 0,
                               "motion": motion(i, k, kind, w, h, W, H, r.max_upscale)})
            rel_from += sn
        trs = look.get("transitions") or r.transitions or ["none"]
        out_scenes.append({
            "id": asset.scene_id, "kind": kind, "src": rel, "width": w, "height": h,
            "from": start, "frames": n, "videoFrames": vf,
            "transition": "none" if i == 0 else trs[(i - 1) % len(trs)],
            "shots": plan_shots, **({"graphic": asset.graphic} if asset.graphic else {})})
        start += n
    # Item badges ("#5", "FACT 1"): one span per run of scenes with the same badge
    spans: list[dict] = []
    for sc, b in zip(out_scenes, badges or [""] * len(out_scenes), strict=True):
        if not b:
            continue
        if spans and spans[-1]["text"] == b and spans[-1]["to"] == sc["from"]:
            spans[-1]["to"] = sc["from"] + sc["frames"]
        else:
            spans.append({"text": b, "from": sc["from"], "to": sc["from"] + sc["frames"]})
    return {
        "width": W, "height": H, "fps": r.fps, "durationInFrames": total,
        "badges": spans,
        "watermark": {"src": watermark, "width": r.watermark_width, "top": r.watermark_top,
                      "margin": r.watermark_margin, "opacity": r.watermark_opacity,
                      "corner": r.watermark_corner} if watermark else None,
        "transitionFrames": max(0, round(look.get("transition_s", r.transition_s) * r.fps)),
        "scenes": out_scenes, "captions": captions,
        "captionStyle": {
            "fontSize": sub.font_size, "color": ass_to_css(sub.primary_colour),
            "accent": (look.get("accent") or ass_to_css(sub.accent_colour))
            if sub.style == "words" else ass_to_css(sub.primary_colour),
            "uppercase": bool(look.get("uppercase")),
            "outline": ass_to_css(sub.outline_colour), "outlineWidth": sub.outline,
            "bottom": sub.margin_v, "maxWidth": W - sub.margin_l - sub.margin_r},
    }


def project_dir(s: Settings) -> Path:
    return s.project_root / "video"


def available(s: Settings) -> tuple[bool, str]:
    d = project_dir(s)
    if shutil.which("node") is None:
        return False, "Node.js not found"
    if not (d / "node_modules" / "@remotion" / "renderer").is_dir():
        return False, "Remotion not installed: run 'cd video && npm ci'"
    return True, "ok"


def prepare_picture(src: Path, out: Path, W: int, H: int, timeout: float = 120,
                    log_file: Path | None = None) -> tuple[int, int]:
    """Copy a picture for Remotion as a high-quality JPEG, shrunk only when it has far
    more pixels than the frame needs (faster to decode, no visible difference)."""
    w, h, _ = media.media_dims(src)
    if not w or not h:
        raise ToolFailed(f"cannot read picture size: {src.name}")
    k = min(1.0, MAX_PREP_SCALE * cover_scale(w, h, W, H))
    nw, nh = max(2, round(w * k / 2) * 2), max(2, round(h * k / 2) * 2)
    if not out.is_file():
        from .util import run
        run(["ffmpeg", "-hide_banner", "-y", "-nostdin", "-i", str(src), "-vf",
             f"scale={nw}:{nh}:flags=lanczos,format=yuvj444p", "-frames:v", "1",
             "-q:v", "1", "-update", "1", str(tmp_path_for(out))],
            timeout=timeout, log_file=log_file)
        tmp_path_for(out).replace(out)
    return nw, nh


def tabs(configured: int) -> int:
    """Browser tabs that draw side by side: at most the configured number, fewer when memory
    or processors are short (more tabs ran the machine out of memory on long videos)."""
    import os

    from .resources import meminfo_mib
    free = meminfo_mib().get("MemAvailable", 0)
    return max(1, min(configured, (os.cpu_count() or 4) // 2, (free - 3500) // 450))


def render_video(s: Settings, plan: dict, public: Path, out: Path, preview: bool,
                 log_file: Path, progress=None) -> float:
    """Run Remotion; returns seconds taken. Raises ToolFailed / ProviderUnavailable."""
    ok, why = available(s)
    if not ok:
        raise ProviderUnavailable(f"Remotion unavailable: {why}")
    r = s.render
    plan_file = public.parent / "plan.json"
    write_json(plan_file, plan)
    argv = ["node", str(project_dir(s) / "render.mjs"), "--plan", str(plan_file),
            "--public", str(public), "--out", str(out),
            "--scale", str(r.preview_width / r.width) if preview else "1",
            # the encoder preset and the number of tabs only change the speed (measured on this
            # machine: 66 s → 53 s at the same size and quality factor), so they are not part
            # of the settings that decide whether a video is current
            "--crf", str(r.remotion_crf), "--preset", "veryfast",
            "--concurrency", str(tabs(r.remotion_concurrency))]
    t0 = time.monotonic()
    log_file.parent.mkdir(parents=True, exist_ok=True)
    tail: list[str] = []
    with open(log_file, "a", encoding="utf-8") as lf:
        lf.write(f"\n### {utcnow()} remotion\n{' '.join(argv)}\n")
        proc = subprocess.Popen(argv, cwd=project_dir(s), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                if time.monotonic() - t0 > r.final_timeout_s:
                    proc.kill()
                    raise ToolFailed(f"Remotion timed out after {r.final_timeout_s:.0f}s")
                line = line.rstrip()
                if line.startswith("PROGRESS "):
                    if progress:
                        progress("Rendering the video", round(float(line[9:]) * 100), 100)
                    continue
                lf.write(line + "\n")
                tail = (tail + [line])[-12:]
        finally:
            if proc.poll() is None:
                proc.wait(timeout=30)
    if proc.returncode != 0 or not out.is_file():
        raise ToolFailed("Remotion render failed (exit {}):\n{}".format(
            proc.returncode, "\n".join(tail)))
    return time.monotonic() - t0


def mux_cmd(video: Path, audio: Path, total_s: float, s: Settings, out: Path) -> list[str]:
    """Picture track (copied, not re-encoded) + normalised mix → final MP4."""
    r = s.render
    return ["ffmpeg", "-hide_banner", "-y", "-nostdin", "-i", str(video), "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-c:a", "aac", "-b:a", r.audio_bitrate, "-ar", str(r.audio_rate), "-ac", "2",
            "-t", f"{total_s:.3f}", "-movflags", "+faststart", str(out)]


def scene_still_plan(graphic: dict, width: int, height: int, category: str = "WHY",
                     frames: int = 90, outro: dict | None = None) -> dict:
    """A one-scene render plan (no audio, no captions) for scene stills and tests."""
    still = {"z0": 1.0, "z1": 1.0, "x0": 0.5, "x1": 0.5, "y0": 0.5, "y1": 0.5}
    return {
        "width": width, "height": height, "fps": 30, "durationInFrames": frames,
        "transitionFrames": 0, "captions": [], "badges": [], "watermark": None,
        "category": category, "outro": outro,
        "scenes": [{"id": "s01", "kind": "graphic", "src": "", "width": width, "height": height,
                    "from": 0, "frames": frames, "videoFrames": 0, "transition": "none",
                    "shots": [{"from": 0, "frames": frames, "punch": False, "motion": still}],
                    "graphic": graphic}],
        "captionStyle": {"fontSize": 90, "color": "#ffffff", "accent": "#ffd43b",
                         "uppercase": False, "outline": "#000000", "outlineWidth": 6,
                         "bottom": 600, "maxWidth": 900},
    }


def render_stills(s: Settings, jobs: list[dict], public: Path, work: Path,
                  timeout: float = 900) -> list[str]:
    """Render still frames (jobs: plan, frame, out, scale) with one bundle. Returns the
    output lines ("OK path" / "FAIL path error")."""
    ok, why = available(s)
    if not ok:
        raise ProviderUnavailable(f"Remotion unavailable: {why}")
    work.mkdir(parents=True, exist_ok=True)
    jobs_file = work / "stills.json"
    write_json(jobs_file, jobs)
    proc = subprocess.run(["node", str(project_dir(s) / "stills.mjs"), "--jobs", str(jobs_file),
                           "--public", str(public)], cwd=project_dir(s), capture_output=True,
                          text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    return [ln for ln in proc.stdout.splitlines() if ln.startswith(("OK ", "FAIL "))]
