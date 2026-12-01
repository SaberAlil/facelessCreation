"""5WKnow editorial plan: import topics.json into SQLite and read it back by date.

The questions are editorial proposals, not verified claims (research_status "unverified").
Import is idempotent: existing topics are never overwritten, so revisions you make later
(question wording, status) survive a re-import; a changed seed question is only reported.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .db import Database
from .util import ValidationFailed, utcnow

CATEGORIES = ("WHO", "WHAT", "WHERE", "WHEN", "WHY")
STATES = ("planned", "researching", "scripted", "rendering", "qa_passed", "queued",
          "publishing", "published", "failed", "blocked")


def normalize(text: str) -> str:
    """Question text for duplicate detection: lower case, letters and digits only."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def load_plan(path: Path) -> list[dict[str, Any]]:
    """Validated topics from topics.json: one WHO/WHAT/WHERE/WHEN/WHY per date, consecutive
    dates, unique ids and questions. Raises ValidationFailed listing every problem."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValidationFailed(f"cannot read {path.name}: {e}") from e
    errors: list[str] = []
    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_q: dict[str, str] = {}
    prev: date | None = None
    days = data.get("days") if isinstance(data, dict) else None
    if not isinstance(days, list) or not days:
        raise ValidationFailed(f"{path.name}: expected an object with a 'days' list")
    for day in days:
        try:
            d = date.fromisoformat(str(day.get("date")))
        except ValueError:
            errors.append(f"bad date {day.get('date')!r}")
            continue
        if prev is not None and d != prev + timedelta(days=1):
            errors.append(f"{d}: dates must be consecutive (previous {prev})")
        prev = d
        cats = [str(t.get("category", "")).upper() for t in day.get("topics", [])]
        if sorted(cats) != sorted(CATEGORIES):
            errors.append(f"{d}: needs exactly one of each {'/'.join(CATEGORIES)} (has {cats})")
        for t in day.get("topics", []):
            tid = str(t.get("topic_id", ""))
            q = " ".join(str(t.get("question", "")).split())
            cat = str(t.get("category", "")).upper()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-(who|what|where|when|why)", tid) or \
                    not tid.startswith(d.isoformat()) or not tid.endswith(cat.lower()):
                errors.append(f"{d}: bad topic_id {tid!r} for {cat}")
            if tid in seen_ids:
                errors.append(f"duplicate topic_id {tid}")
            seen_ids.add(tid)
            if len(q) < 10 or len(q) > 300 or not q.endswith("?"):
                errors.append(f"{tid}: question must be a 10-300 character question")
            n = normalize(q)
            if n in seen_q:
                errors.append(f"{tid}: same question as {seen_q[n]}")
            seen_q[n] = tid
            out.append({"topic_id": tid, "date": d.isoformat(), "category": cat,
                        "domain": str(t.get("domain", "")).strip(),
                        "subject": str(t.get("subject", "")).strip(), "question": q})
    if errors:
        more = f"\n… and {len(errors) - 20} more" if len(errors) > 20 else ""
        raise ValidationFailed(f"{path.name}: {len(errors)} problems:\n" +
                               "\n".join(errors[:20]) + more)
    return out


def import_plan(db: Database, path: Path) -> dict[str, Any]:
    """Add new topics; keep existing ones (and their revisions). Returns counts."""
    plan = load_plan(path)
    now = utcnow()
    added, kept, seed_changed = 0, 0, []
    with db.connect() as c:
        for t in plan:
            row = c.execute("SELECT original_question FROM topics WHERE topic_id = ?",
                            (t["topic_id"],)).fetchone()
            if row:
                kept += 1
                if row["original_question"] != t["question"]:
                    seed_changed.append(t["topic_id"])
                continue
            clash = c.execute("SELECT topic_id FROM topics WHERE date = ? AND category = ?",
                              (t["date"], t["category"])).fetchone()
            if clash:  # a replacement topic already holds this slot
                kept += 1
                continue
            c.execute(
                "INSERT INTO topics(topic_id, date, category, domain, subject, question, "
                "original_question, status, research_status, revisions, source_file, imported, "
                "updated) VALUES (?,?,?,?,?,?,?,'planned','unverified','[]',?,?,?)",
                (t["topic_id"], t["date"], t["category"], t["domain"], t["subject"],
                 t["question"], t["question"], str(path), now, now))
            added += 1
        c.execute("INSERT INTO events(ts, topic_id, kind, detail) VALUES (?,?,?,?)",
                  (now, None, "topics_import", json.dumps(
                      {"file": str(path), "added": added, "kept": kept,
                       "seed_changed": seed_changed[:50]})))
    return {"topics": len(plan), "added": added, "kept": kept,
            "seed_changed": seed_changed, "first": plan[0]["date"], "last": plan[-1]["date"]}


def topics_on(db: Database, day: str) -> list[dict[str, Any]]:
    """The five topics of a date, in WHO..WHY order."""
    rows = db.all("SELECT * FROM topics WHERE date = ?", (day,))
    return sorted(rows, key=lambda r: CATEGORIES.index(r["category"]))


def get_topic(db: Database, topic_id: str) -> dict[str, Any]:
    row = db.one("SELECT * FROM topics WHERE topic_id = ?", (topic_id,))
    if not row:
        raise ValidationFailed(f"no topic {topic_id!r}",
                               hint="import the plan: faceless topics import")
    return row


def revise(db: Database, topic_id: str, reason: str, **changes: str) -> dict[str, Any]:
    """Change a topic's question/status/research_status, keeping the history."""
    allowed = {"question", "status", "research_status", "subject"}
    bad = set(changes) - allowed
    if bad:
        raise ValidationFailed(f"cannot change {', '.join(sorted(bad))}")
    if "status" in changes and changes["status"] not in STATES:
        raise ValidationFailed(f"unknown status {changes['status']!r}")
    if not reason.strip():
        raise ValidationFailed("give a reason for the change")
    t = get_topic(db, topic_id)
    if "question" in changes:
        q = " ".join(changes["question"].split())
        if not 10 <= len(q) <= 300 or not q.endswith("?"):
            raise ValidationFailed("question must be a 10-300 character question")
        if any(normalize(row["question"]) == normalize(q) for row in db.all(
                "SELECT question FROM topics WHERE topic_id != ?", (topic_id,))):
            raise ValidationFailed("duplicate question")
        changes["question"] = q
        changes["research_status"] = "unverified"
    now = utcnow()
    hist = json.loads(t["revisions"])
    for k, v in changes.items():
        if t[k] != v:
            hist.append({"ts": now, "field": k, "old": t[k], "new": v, "reason": reason})
    with db.connect() as c:
        sets = ", ".join(f"{k} = ?" for k in changes)
        c.execute(f"UPDATE topics SET {sets}, revisions = ?, updated = ? WHERE topic_id = ?",  # noqa: S608 (keys allowlisted)
                  (*changes.values(), json.dumps(hist), now, topic_id))
        c.execute("INSERT INTO events(ts, topic_id, kind, detail) VALUES (?,?,?,?)",
                  (now, topic_id, "topic_revised", json.dumps({**changes, "reason": reason})))
    return get_topic(db, topic_id)


def summary(db: Database) -> dict[str, Any]:
    rows = db.all("SELECT status, COUNT(*) AS n FROM topics GROUP BY status")
    span = db.one("SELECT MIN(date) AS first, MAX(date) AS last, COUNT(*) AS n FROM topics")
    return {"total": span["n"] if span else 0, "first": span and span["first"],
            "last": span and span["last"], "by_status": {r["status"]: r["n"] for r in rows}}
