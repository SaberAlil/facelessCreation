"""5WKnow rules: duration gates, zero-cost configuration, and the topics.json plan import."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from faceless_studio.config import FiveWConfig, Settings
from faceless_studio.db import Database
from faceless_studio.topics import import_plan, load_plan, revise, summary, topics_on
from faceless_studio.util import ValidationFailed

REPO = Path(__file__).resolve().parents[2]
TOPICS = REPO / "5wknow-master" / "topics.json"


@pytest.mark.parametrize("seconds,ok", [
    (59.99, False), (60.0, False), (60.01, True), (80.0, True), (89.99, True), (90.0, False),
    (90.01, False)])
def test_short_gate_is_exclusive(seconds, ok):
    assert FiveWConfig().short.ok(seconds) is ok


@pytest.mark.parametrize("seconds,ok", [
    (359.99, False), (360.0, True), (480.0, True), (600.0, True), (600.01, False)])
def test_long_gate_is_inclusive(seconds, ok):
    assert FiveWConfig().long.ok(seconds) is ok


def test_gate_follows_the_shape():
    s = Settings()
    assert s.duration_gate() is s.fivew.short and s.fivew.short.describe() == "> 60 s and < 90 s"
    assert s.for_shape("long").duration_gate().describe() == "≥ 360 s and ≤ 600 s"


@pytest.mark.parametrize("field,value", [
    ("paid_services_allowed", True), ("paid_apis_allowed", True), ("paid_assets_allowed", True),
    ("monthly_api_budget", 5.0), ("categories", ["WHO", "WHAT"]),
    ("schedule", {"WHO": "25:00"})])
def test_config_refuses_paid_or_invalid(field, value):
    with pytest.raises(ValueError):
        FiveWConfig(**{field: value})


def test_safe_defaults():
    f = FiveWConfig()
    assert not f.publish_enabled and f.monthly_api_budget == 0 and f.reuse_short_master
    assert f.timezone == "Europe/Rome" and f.reserve_days == 7 and f.max_retries == 3


@pytest.mark.skipif(not TOPICS.is_file(), reason="5wknow-master/topics.json not present")
def test_real_plan_is_valid():
    plan = load_plan(TOPICS)
    assert len(plan) == 1975 and plan[0]["date"] == "2026-12-02"
    assert plan[-1]["date"] == "2027-12-31"
    assert {t["category"] for t in plan[:5]} == {"WHO", "WHAT", "WHERE", "WHEN", "WHY"}


def _plan(tmp_path: Path, days: list[dict]) -> Path:
    p = tmp_path / "topics.json"
    p.write_text(json.dumps({"timezone": "Europe/Rome", "days": days}), encoding="utf-8")
    return p


def _day(d: str, questions: dict[str, str] | None = None) -> dict:
    cats = ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]
    q = questions or {}
    return {"date": d, "topics": [
        {"category": c, "topic_id": f"{d}-{c.lower()}", "domain": "Test", "subject": "s",
         "question": q.get(c, f"{c.title()} question for {d} here?")} for c in cats]}


def test_import_is_idempotent_and_keeps_revisions(tmp_path):
    db = Database(tmp_path / "db.sqlite3")
    p = _plan(tmp_path, [_day("2026-12-02"), _day("2026-12-03")])
    r = import_plan(db, p)
    assert (r["added"], r["kept"]) == (10, 0)
    t = revise(db, "2026-12-02-who", "clearer wording",
               question="Who first explained black holes?")
    assert t["original_question"] != t["question"]
    assert json.loads(t["revisions"])[0]["reason"] == "clearer wording"
    r = import_plan(db, p)  # again: nothing added, the revision survives
    assert (r["added"], r["kept"]) == (0, 10)
    assert topics_on(db, "2026-12-02")[0]["question"] == "Who first explained black holes?"
    assert [x["category"] for x in topics_on(db, "2026-12-02")] == \
        ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]
    assert summary(db)["by_status"] == {"planned": 10}
    with pytest.raises(ValidationFailed, match="unknown status"):
        revise(db, "2026-12-02-who", "x", status="done")


@pytest.mark.parametrize("days,msg", [
    ([_day("2026-12-02"), _day("2026-12-04")], "consecutive"),
    ([{**_day("2026-12-02"), "topics": _day("2026-12-02")["topics"][:4]}], "exactly one"),
    ([_day("2026-12-02", {"WHO": "Same question?", "WHAT": "same   QUESTION?"})],
     "same question"),
    ([_day("2026-12-02", {"WHY": "not a question"})], "question must be"),
])
def test_invalid_plans_are_rejected(tmp_path, days, msg):
    with pytest.raises(ValidationFailed, match=msg):
        load_plan(_plan(tmp_path, days))


def test_speaking_rate_brings_slow_and_fast_voices_to_the_target():
    from faceless_studio.config import TTSConfig
    from faceless_studio.voice import _speaking_rate

    class Voice:
        name = "kokoro"

        def __init__(self, speed=1.0):
            self.cfg = TTSConfig(speed=speed)

    s = Settings()
    pause, tail = 0.25, 0.7
    slow = [125.7 / 13] * 13          # Nicole: 129.7 s with pauses → as fast as allowed
    assert _speaking_rate(s, Voice(), slow, pause, tail) == 1.3
    fine = [76.0 / 13] * 13           # inside 60-90 s: unchanged
    assert _speaking_rate(s, Voice(), fine, pause, tail) is None
    quick = [50.0 / 13] * 13          # too short (≈53.7 s): slow down towards 80 s
    r = _speaking_rate(s, Voice(), quick, pause, tail)
    assert r is not None and 0.8 <= r < 1.0
    other = Voice()
    other.name = "espeak"             # voices without a rate setting are left alone
    assert _speaking_rate(s, other, slow, pause, tail) is None
    long = s.for_shape("long")        # long videos aim for 8 minutes
    assert _speaking_rate(long, Voice(), [700 / 40] * 40, pause, tail) > 1.0
