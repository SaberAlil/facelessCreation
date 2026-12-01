"""Topic scoring (master prompt V2 §10) with transparent fallbacks.

Weights: curiosity 25 %, search demand 20 %, channel performance 20 %, visual potential
15 %, originality 10 %, source reliability 10 %. A component without real data is
recorded as ``unavailable`` (never guessed) and the weights of the available ones are
renormalised; the result says which components it used. Source reliability is also an
eligibility gate: a topic whose evidence failed is not eligible until it is fixed.

The rule-based components are heuristics on the question text, labelled as such:
- curiosity: "why/how" questions, surprising or superlative framing, a concrete subject;
- visual potential: places (maps), years (timelines), numbers/comparisons (charts);
- originality: 1 − the highest similarity to other topics and produced videos.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .topics import content_words, duplicates

WEIGHTS = {"curiosity": 0.25, "search_demand": 0.20, "channel_performance": 0.20,
           "visual_potential": 0.15, "originality": 0.10, "source_reliability": 0.10}
_SURPRISE = re.compile(r"\b(really|actually|secret|hidden|strange|weird|surprising|myth|"
                       r"mystery|first|largest|smallest|fastest|oldest|deepest|highest|never|"
                       r"invisible|impossible|disappear|without)\b", re.I)
_PLACE = re.compile(r"\b(where|country|city|ocean|sea|island|mountain|desert|river|world|"
                    r"europe|asia|africa|america|antarctica|planet|moon|mars|space)\b", re.I)
_TIME = re.compile(r"\b(when|year|century|ancient|history|invented|discovered|began|first|"
                   r"\d{3,4}s?)\b", re.I)
_NUMBER = re.compile(r"\b(how (many|much|big|far|fast|long|old)|size|distance|speed|bigger|"
                     r"smaller|compare|versus|vs|percent|million|billion)\b", re.I)


def curiosity(question: str) -> float:
    s = 0.4
    if re.match(r"(why|how)\b", question, re.I):
        s += 0.2
    if _SURPRISE.search(question):
        s += 0.2
    if len(content_words(question)) >= 3:
        s += 0.1
    if len(question) > 110:
        s -= 0.1  # long questions are harder to hook with
    return round(max(0.0, min(1.0, s)), 2)


def visual_potential(question: str, domain: str) -> float:
    text = f"{question} {domain}"
    hits = sum(bool(p.search(text)) for p in (_PLACE, _TIME, _NUMBER))
    if re.search(r"space|astronom|geograph|earth|nature|engineer", domain, re.I):
        hits += 1
    return round(min(1.0, 0.3 + 0.2 * hits), 2)


def score_topic(db: Any, topic: dict[str, Any]) -> dict[str, Any]:
    q = topic["question"]
    comps: dict[str, dict[str, Any]] = {}
    comps["curiosity"] = {"value": curiosity(q), "method": "rule-based heuristic"}
    comps["visual_potential"] = {"value": visual_potential(q, topic.get("domain", "")),
                                 "method": "rule-based heuristic"}
    dup = duplicates(db, q, exclude=topic["topic_id"], threshold=0.3)
    top = dup[0]["similarity"] if dup else 0.0
    comps["originality"] = {"value": round(1 - top, 2),
                            "method": "1 − highest similarity to other topics/videos",
                            "nearest": dup[0] if dup else None}
    comps["search_demand"] = {"value": None, "method": "unavailable: no authorised search-"
                              "demand data imported"}
    perf = _category_performance(db, topic["category"])
    comps["channel_performance"] = perf
    rs = topic.get("research_status", "unverified")
    rel = {"verified": 1.0, "accepted": 0.7}.get(rs)
    comps["source_reliability"] = {"value": rel, "method": f"evidence status: {rs}"
                                   + ("" if rel is not None else " (not checked yet)")}
    avail = {k: v["value"] for k, v in comps.items() if v["value"] is not None}
    wsum = sum(WEIGHTS[k] for k in avail)
    total = round(sum(WEIGHTS[k] * v for k, v in avail.items()) / wsum, 3) if wsum else None
    eligible = rs not in ("insufficient", "stale") and topic.get("status") != "blocked"
    return {"topic_id": topic["topic_id"], "score": total, "eligible": eligible,
            "components": comps, "used": sorted(avail),
            "unavailable": sorted(set(WEIGHTS) - set(avail)),
            "note": "weights renormalised over the available components"}


MIN_VIDEOS = 10


def _category_performance(db: Any, category: str) -> dict[str, Any]:
    """Median views of this category's videos vs the channel (latest lifetime snapshots),
    only once enough videos have data."""
    rows = db.all(
        "SELECT s.metrics, t.category FROM analytics_snapshots s JOIN topic_jobs j ON "
        "s.job_id = j.job_id JOIN topics t ON t.topic_id = j.topic_id WHERE s.period = "
        "'lifetime'")
    views = [(r["category"], json.loads(r["metrics"]).get("views")) for r in rows]
    views = [(c, v) for c, v in views if v is not None]
    if len(views) < MIN_VIDEOS:
        return {"value": None, "method": f"unavailable: analytics for {len(views)} video(s), "
                f"{MIN_VIDEOS} needed"}
    allv = sorted(v for _, v in views)
    mine = sorted(v for c, v in views if c == category)
    if not mine:
        return {"value": None, "method": "unavailable: no videos of this category with data"}
    med = allv[len(allv) // 2] or 1
    ratio = mine[len(mine) // 2] / med
    return {"value": round(max(0.0, min(1.0, ratio / 2)), 2),
            "method": f"category median views / channel median = {ratio:.2f}"}
