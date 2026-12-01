"""Title candidates (master prompt V2 §19): at least five per video, built only from words
already in the question, the script and the subject (no new claims), checked against the
platform rules and stored for later A/B comparison. The selected title is the script's
own YouTube title when it passes, else the best valid candidate."""

from __future__ import annotations

import re
from typing import Any

from .thumbnails import CLICKBAIT

MAX = 100


def problems(title: str) -> list[str]:
    out = []
    if not 10 <= len(title) <= MAX:
        out.append(f"length {len(title)} (10-{MAX})")
    words = re.findall(r"[A-Za-z']+", title)
    caps = [w for w in words if len(w) > 3 and w.isupper()]
    if len(caps) > 1:
        out.append("excessive capitals")
    if {w.lower() for w in words} & CLICKBAIT:
        out.append("clickbait word")
    if "<" in title or ">" in title:
        out.append("angle brackets (YouTube refuses them)")
    if title.count("!") > 1 or title.count("?") > 1:
        out.append("repeated punctuation")
    return out


def candidates(question: str, title: str, youtube_title: str, subject: str = "",
               fmt: str = "short") -> dict[str, Any]:
    subj = re.sub(r"\s*\([^)]*\)", "", subject).strip()
    raw = [youtube_title, title, question]
    if subj:
        raw += [f"{subj}: {question}", f"{subj} Explained", f"The Story of {subj}"]
    if fmt == "long":
        raw.append(f"{question} (Full Story)")
    else:
        raw.append(f"{question} #Shorts")
    seen, out = set(), []
    for t in raw:
        t = " ".join((t or "").split())
        if not t or t.lower() in seen:
            continue
        seen.add(t.lower())
        out.append({"title": t, "problems": problems(t)})
    valid = [c for c in out if not c["problems"]]
    chosen = next((c["title"] for c in valid if c["title"] == youtube_title), None) or \
        (valid[0]["title"] if valid else None)
    return {"candidates": out, "selected": chosen, "valid": len(valid)}
