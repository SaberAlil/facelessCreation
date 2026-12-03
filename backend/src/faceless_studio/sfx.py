"""Sound effects: a few soft sounds, synthesised here (no files, no licences).

Placed by rule from the scene plan, never by chance: the opening, a figure appearing, a map or
a drawing popping in, and only some of the cuts. ``GAP`` keeps them apart and ``MAX`` caps
them, so the narration always leads."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

RATE = 48000
GAP = {"short": 5.0, "long": 11.0}  # seconds between two sounds
MAX = {"short": 9, "long": 36}
LEVEL = {"whoosh": 0.10, "pop": 0.13, "ding": 0.09, "hit": 0.20}  # peak, before the loudness pass
# the sound of a scene type (others: a soft whoosh on the cut, if one is due)
SOUND = {"BigNumber": "ding", "Counter": "ding", "PieChart": "ding", "BarChart": "pop",
         "LineChart": "whoosh", "ObjectRow": "pop", "ObjectAnimation": "pop",
         "MapZoom": "whoosh", "WorldMap": "pop", "ImageReveal": "whoosh",
         "SceneryAnimation": "whoosh", "Timeline": "pop", "MythVsFact": "hit",
         "AnswerReveal": "ding"}


def plan(types: list[str], starts: list[float], duration: float, shape: str = "short",
         outro_start: float | None = None) -> list[tuple[float, str]]:
    """(second, sound) pairs, in order. ``types``: scene type ("" = a picture) per scene."""
    out: list[tuple[float, str]] = [(0.05, "hit")]
    end = duration if outro_start is None else outro_start
    # figures and maps first; plain cuts only fill what is left
    wanted = [(0 if t in SOUND else 1, round(s, 3), SOUND.get(t, "whoosh"))
              for t, s in zip(types, starts, strict=True) if 0 < s < end - 2]
    for _rank, s, kind in sorted(wanted):
        if len(out) >= MAX[shape] - 1:
            break
        if all(abs(s - o) >= GAP[shape] for o, _ in out):
            out.append((s, kind))
    if outro_start is not None:
        out.append((round(outro_start, 3), "ding"))
    return sorted(out)


def _sound(kind: str) -> Any:
    import numpy as np
    if kind == "whoosh":
        n = int(0.55 * RATE)
        t = np.arange(n) / n
        noise = np.random.default_rng(7).standard_normal(n)
        out = np.zeros(n)  # band of noise that rises and falls
        spec = np.fft.rfft(noise)
        f = np.fft.rfftfreq(n, 1 / RATE)
        for c, w in ((500, 0.0), (1100, 0.5), (2000, 1.0)):
            band = np.fft.irfft(spec * np.exp(-((f - c) / (c * 0.45)) ** 2), n)
            out += band * np.exp(-((t - 0.25 - 0.3 * w) / 0.17) ** 2)
        out *= np.sin(np.pi * t) ** 1.5
    elif kind == "pop":
        n = int(0.14 * RATE)
        t = np.arange(n) / RATE
        out = np.sin(2 * np.pi * (520 * t - 900 * t ** 2)) * np.exp(-t * 34)
    elif kind == "ding":
        n = int(0.9 * RATE)
        t = np.arange(n) / RATE
        out = sum(a * np.sin(2 * np.pi * h * t) * np.exp(-t * d)
                  for h, a, d in ((988, 1.0, 5.5), (1976, 0.35, 8), (2964, 0.12, 11)))
    else:  # hit: a low, soft thump
        n = int(0.7 * RATE)
        t = np.arange(n) / RATE
        out = np.sin(2 * np.pi * (72 * t - 18 * t ** 2)) * np.exp(-t * 6.5)
    ramp = min(len(out) // 2, int(0.004 * RATE))  # no clicks
    out[:ramp] *= np.linspace(0, 1, ramp)
    out[-ramp:] *= np.linspace(1, 0, ramp)
    return out / max(1e-9, float(np.abs(out).max())) * LEVEL[kind]


def write_track(events: list[tuple[float, str]], duration: float, out: Path) -> Path:
    """The whole effects track as one mono WAV as long as the video."""
    import numpy as np
    track = np.zeros(int(duration * RATE) + 1)
    sounds: dict[str, Any] = {}
    for at, kind in events:
        snd = sounds.setdefault(kind, _sound(kind))
        i = int(at * RATE)
        n = min(len(snd), len(track) - i)
        if n > 0:
            track[i:i + n] += snd[:n]
    pcm = (np.clip(track, -1, 1) * 32767).astype("<i2")
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return out
