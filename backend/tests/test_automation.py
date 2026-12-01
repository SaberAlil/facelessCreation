"""Master prompt V2 Phases 5, 8, 9: durable queue, scheduler/DST, daily orchestration,
publishing safety, analytics and revenue (offline; uploads are never performed)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import pytest

from faceless_studio import analytics, automation, publishing, storage
from faceless_studio.schedule import local_to_utc, production_dates, slots
from faceless_studio.schemas import JobState
from faceless_studio.taskqueue import Queue, QueueWorker
from faceless_studio.util import GateError, ValidationFailed


@pytest.fixture
def q(pipeline):
    return Queue(pipeline.studio.db, max_attempts=3, backoff_s=10, lease_s=60)


# ------------------------------------------------------------------ queue
def test_enqueue_validates_and_is_idempotent(q):
    with pytest.raises(ValidationFailed, match="unknown task type"):
        q.enqueue("rm -rf", {})
    with pytest.raises(Exception):  # noqa: B017 (pydantic: bad job id)
        q.enqueue("qa", {"job_id": "../etc"})
    a = q.enqueue("qa", {"job_id": "job-one"}, idempotency_key="k1")
    b = q.enqueue("qa", {"job_id": "job-one"}, idempotency_key="k1")
    assert a["id"] == b["id"] and q.counts() == {"queued": 1}


def test_claim_priority_and_one_task_per_job(q):
    low = q.enqueue("qa", {"job_id": "job-a"}, priority=9)
    high = q.enqueue("evidence", {"job_id": "job-a"}, priority=1)
    other = q.enqueue("qa", {"job_id": "job-b"}, priority=5)
    t1 = q.claim("w1")
    assert t1["id"] == high["id"]
    t2 = q.claim("w2")  # job-a is busy: the next free job is taken instead
    assert t2["id"] == other["id"]
    assert q.claim("w3") is None  # job-a's second task waits
    q.finish(t1["id"], "w1", {})
    assert q.claim("w3")["id"] == low["id"]


def test_retry_backoff_dead_letter_and_gate(q):
    t = q.enqueue("qa", {"job_id": "job-a"})
    c = q.claim("w")
    assert q.fail(c["id"], "w", OSError("disk hiccup")) == "queued"
    row = q.get(t["id"])
    assert row["error_class"] == "transient" and row["not_before"] > c["started"]
    assert q.claim("w") is None  # backoff not over
    for _ in range(2):  # attempts 2 and 3
        q.db.execute("UPDATE tasks SET not_before = '2000-01-01' WHERE id = ?", (t["id"],))
        c = q.claim("w")
        status = q.fail(c["id"], "w", OSError("again"))
    assert status == "dead" and q.get(t["id"])["attempts"] == 3
    g = q.enqueue("qa", {"job_id": "job-b"})
    c = q.claim("w")
    assert q.fail(c["id"], "w", GateError("needs the owner")) == "failed"  # no retry
    assert q.retry(g["id"])["status"] == "queued"


def test_worker_crash_is_recovered_without_duplicates(q):
    t = q.enqueue("qa", {"job_id": "job-a"})
    q.claim("crashed-worker")
    q.db.execute("UPDATE tasks SET lease_until = '2000-01-01T00:00:00+00:00' WHERE id = ?",
                 (t["id"],))
    assert q.recover() == [t["id"]]
    row = q.get(t["id"])
    assert row["status"] == "queued" and row["error_class"] == "lost"
    assert q.claim("new-worker")["id"] == t["id"]
    assert q.counts() == {"running": 1}


def test_pause_emergency_stop_cancel_and_dependencies(q):
    a = q.enqueue("qa", {"job_id": "job-a"})
    b = q.enqueue("export", {"job_id": "job-b"}, depends_on=[a["id"]])
    q.set_control("queue_paused", "1")
    assert q.claim("w") is None
    q.set_control("queue_paused", "0")
    q.set_control("emergency_stop", "1", "test")
    assert q.claim("w") is None
    q.set_control("emergency_stop", "0")
    c = q.claim("w")
    assert c["id"] == a["id"] and q.claim("w") is None  # b waits for a
    q.cancel(a["id"])
    assert q.get(a["id"])["cancel_requested"] == 1  # running: finishes its write first
    q.fail(a["id"], "w", OSError("x"))  # cancelled tasks are not retried
    assert q.get(a["id"])["status"] == "dead"
    assert q.claim("w") is None and q.get(b["id"])["status"] == "cancelled"


def test_queue_worker_runs_handlers(pipeline, q):
    seen = []
    w = QueueWorker(q, {"qa": lambda p, c: seen.append(p["job_id"]) or {"ok": 1},
                        "evidence": lambda p, c: (_ for _ in ()).throw(ValueError("bug"))})
    q.enqueue("qa", {"job_id": "job-a"})
    q.enqueue("evidence", {"job_id": "job-b"})
    assert w.run_once()["status"] == "done" and seen == ["job-a"]
    r = w.run_once()
    assert r["status"] == "queued" and r["error_class"] == "bug"  # retried later
    assert q.logs(r["id"])[-1]["level"] == "error"


# -------------------------------------------------------------- schedule
def test_dst_slots_keep_local_time(settings):
    winter = slots(settings, date(2027, 1, 15))
    summer = slots(settings, date(2027, 7, 15))
    w_who = [x for x in winter if x["category"] == "WHO"]
    s_who = [x for x in summer if x["category"] == "WHO"]
    assert [x["format"] for x in w_who] == ["long", "short"]  # long first
    assert w_who[0]["utc"].startswith("2027-01-15T08:00") and \
        s_who[0]["utc"].startswith("2027-07-15T07:00")
    assert all(x["local"][11:16] == "09:00" for x in (w_who[0], s_who[0]))
    assert w_who[1]["utc"].startswith("2027-01-15T08:45")  # Short 45 min later
    assert len(winter) == 10


def test_dst_gap_and_fold():
    # 28 Mar 2027 02:30 does not exist in Rome: moved to 03:30 CEST
    assert local_to_utc(date(2027, 3, 28), "02:30", "Europe/Rome").isoformat() == \
        "2027-03-28T01:30:00+00:00"
    # 31 Oct 2027 02:30 happens twice: the first (CEST) is used
    assert local_to_utc(date(2027, 10, 31), "02:30", "Europe/Rome").isoformat() == \
        "2027-10-31T00:30:00+00:00"
    # the day of the change keeps 09:00 local
    assert local_to_utc(date(2027, 3, 28), "09:00", "Europe/Rome").hour == 7


def test_production_dates_never_backfill_and_respect_disk(settings):
    now = datetime(2027, 1, 10, 12, tzinfo=UTC)
    d = production_dates(settings, now)
    assert d[0] == date(2027, 1, 10) and len(d) == 7
    assert production_dates(settings, now, days_that_fit=2) == d[:2]
    settings.studio.production_start = "2027-02-01"
    assert production_dates(settings, now)[0] == date(2027, 2, 1)


def _plan_day(pl, tmp_path, day):
    from faceless_studio.topics import import_plan
    f = tmp_path / "plan.json"
    cats = ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]
    f.write_text(json.dumps({"days": [{"date": day, "topics": [
        {"category": c, "topic_id": f"{day}-{c.lower()}", "domain": "d", "subject": "s",
         "question": f"{c.title()} is test question {c} number {i} here?"}
        for i, c in enumerate(cats)]}]}))
    import_plan(pl.studio.db, f)


def test_daily_enqueue_modes_and_no_backfill(pipeline, q, tmp_path):
    pl = pipeline
    pl.s.studio.min_free_gb, pl.s.studio.short_job_gb, pl.s.studio.long_job_gb = 0.5, .01, .01
    from faceless_studio.schedule import today_local
    today = today_local(pl.s)
    past = (today - timedelta(days=3)).isoformat()
    _plan_day(pl, tmp_path, today.isoformat())
    _plan_day(pl, tmp_path, past)
    with pytest.raises(GateError, match="in the past"):
        automation.enqueue_day(pl, q, past)
    dry = automation.enqueue_day(pl, q, today.isoformat(), dry_run=True)
    assert len(dry["queued"]) == 5 and q.counts() == {}
    r = automation.enqueue_day(pl, q, today.isoformat())
    again = automation.enqueue_day(pl, q, today.isoformat())
    assert [x["task"] for x in r["queued"]] == [x["task"] for x in again["queued"]]
    assert q.counts() == {"queued": 5}
    assert automation.enqueue_day(pl, q, past, allow_past=True)["queued"]  # owner's choice
    # scheduler: manual mode and emergency stop do nothing
    automation.set_mode(q, "manual")
    assert automation.scheduler_tick(pl, q)["skipped"] == "manual mode"
    automation.set_mode(q, "approval")
    q.set_control("emergency_stop", "1")
    assert automation.scheduler_tick(pl, q)["skipped"] == "emergency stop"
    with pytest.raises(GateError):
        automation.enqueue_day(pl, q, today.isoformat())
    q.set_control("emergency_stop", "0")
    tick = automation.scheduler_tick(pl, q)
    assert tick["queued"][0]["date"] == today.isoformat()


# ------------------------------------------------------------ publishing
@pytest.fixture
def exported(pipeline, monkeypatch):
    pl = pipeline
    j = pl.studio.create_job("Why is the sky blue today?").id
    p = pl.paths(j)
    p.render_dir.mkdir(parents=True)
    p.final.write_bytes(b"video")
    p.export_dir.mkdir(parents=True)
    (p.export_dir / "youtube-title.txt").write_text("Why the sky is blue\n")
    (p.export_dir / "youtube.txt").write_text("A description.\n")
    (p.export_dir / "tiktok.txt").write_text("A caption.\n")
    monkeypatch.setattr(pl, "refresh", lambda job_id, note="": JobState.EXPORTED)
    from faceless_studio import qa
    monkeypatch.setattr(qa, "load", lambda pl_, job_id: {"overall": "pass"})
    return j


def test_publication_plan_is_idempotent_and_dry_run(pipeline, exported, q):
    pl = pipeline
    rows = publishing.plan(pl, exported)
    assert {(r["platform"], r["mode"]) for r in rows} == {("youtube", "dry_run"),
                                                          ("tiktok", "manual")}
    assert [r["id"] for r in publishing.plan(pl, exported)] == [r["id"] for r in rows]
    yt = next(r for r in rows if r["platform"] == "youtube")
    assert publishing.run(pl, yt["id"], q)["status"] == "validated"  # nothing uploaded
    tt = next(r for r in rows if r["platform"] == "tiktok")
    assert publishing.run(pl, tt["id"], q)["status"] == "manual"
    with pytest.raises(ValidationFailed):
        publishing.record_manual(pl, tt["id"], "https://evil.example/@5wknow/video/1")
    done = publishing.record_manual(pl, tt["id"], "https://www.tiktok.com/@5wknow/video/123")
    assert done["status"] == "published"
    assert publishing.run(pl, tt["id"], q)["status"] == "published"  # never twice


def test_changed_video_and_missed_slot_fail_validation(pipeline, exported, q):
    pl = pipeline
    yt = next(r for r in publishing.plan(pl, exported) if r["platform"] == "youtube")
    publishing.reschedule(pl, yt["id"], "2020-01-01T08:00+00:00")
    assert publishing.missed(pl)[0]["id"] == yt["id"]
    pl.paths(exported).final.write_bytes(b"re-rendered")
    r = publishing.run(pl, yt["id"], q)
    assert r["status"] == "failed" and "changed" in r["error"] and "passed" in r["error"]


def test_live_needs_authorization_and_ambiguous_uploads_need_a_check(pipeline, exported, q,
                                                                     monkeypatch):
    pl = pipeline
    yt = next(r for r in publishing.plan(pl, exported) if r["platform"] == "youtube")
    pl.studio.db.execute("UPDATE publications SET mode='live' WHERE id=?", (yt["id"],))
    with pytest.raises(GateError, match="publish_enabled"):
        publishing.run(pl, yt["id"], q)
    pl.s.fivew.publish_enabled = True
    q.set_control("publish_authorized", "1")

    def boom(pl_, pub):
        raise TimeoutError("connection reset after sending the file")
    monkeypatch.setattr(publishing, "upload_live", boom)
    with pytest.raises(TimeoutError):
        publishing.run(pl, yt["id"], q)
    assert publishing.get(pl.studio.db, yt["id"])["status"] == "needs_check"
    with pytest.raises(GateError, match="unknown outcome"):
        publishing.run(pl, yt["id"], q)  # never retried blindly
    q.set_control("emergency_stop", "1")
    with pytest.raises(GateError, match="emergency stop"):
        publishing.run(pl, yt["id"], q)
    q.set_control("emergency_stop", "0")
    r = publishing.resolve_check(pl, yt["id"], uploaded=True,
                                 url="https://www.youtube.com/watch?v=abc123")
    assert r["status"] == "published"
    # a crash mid-upload is reconciled to needs_check at restart
    pl.studio.db.execute("UPDATE publications SET status='uploading' WHERE id=?", (yt["id"],))
    assert publishing.reconcile(pl) == [yt["id"]]


def test_publish_task_is_never_retried(q):
    q.enqueue("publish", {"publication_id": "pub-abcdef123456"})
    c = q.claim("w")
    assert q.fail(c["id"], "w", TimeoutError("lost")) == "failed"
    with pytest.raises(GateError):
        q.retry(c["id"])


# ------------------------------------------------------------- analytics
ROW = {"platform": "youtube", "remote_id": "abc123", "observed_at": "2026-12-03T10:00:00+01:00",
       "period": "lifetime", "views": "1200", "likes": "50"}


def test_analytics_import_validation_and_nulls(pipeline):
    db = pipeline.studio.db
    with pytest.raises(ValidationFailed, match="nothing imported"):
        analytics.import_rows(db, [ROW, {**ROW, "views": "-5"}], "manual-json")
    assert analytics.snapshots(db) == []  # all-or-nothing
    for bad in ({**ROW, "observed_at": "2026-12-03T10:00:00"}, {**ROW, "revenue": "3"},
                {**ROW, "platform": "myspace"}, {**ROW, "hacked": "1"},
                {**ROW, "period": "day", "period_start": "2026-12-03",
                 "period_end": "2026-12-04"}):
        with pytest.raises(ValidationFailed):
            analytics.import_rows(db, [bad], "manual-csv")
    r = analytics.import_rows(db, [ROW], "manual-csv")
    assert r["inserted"] == 1
    snap = analytics.snapshots(db)[0]
    assert snap["metrics"]["views"] == 1200 and snap["metrics"]["shares"] is None
    assert snap["observed_at"] == "2026-12-03T09:00:00+00:00"
    # the same observation again (other time zone notation) is skipped, not doubled
    r = analytics.import_rows(db, [{**ROW, "observed_at": "2026-12-03T09:00:00Z"}], "x")
    assert r == {"inserted": 0, "duplicates_skipped": 1, "rows": 1}


def test_lifetime_totals_use_latest_snapshot(pipeline):
    db = pipeline.studio.db
    analytics.import_rows(db, [
        ROW, {**ROW, "observed_at": "2026-12-10T10:00:00+01:00", "views": "5000"},
        {**ROW, "remote_id": "xyz789", "views": "100"},
        {**ROW, "platform": "tiktok", "remote_id": "7000001", "views": "999"}], "manual-csv")
    s = analytics.summary(db)
    assert s["youtube"]["totals_latest_lifetime"]["views"] == 5100  # not 6300
    assert s["youtube"]["totals_latest_lifetime"]["shares"] is None  # unavailable
    assert s["tiktok"]["totals_latest_lifetime"]["views"] == 999  # never merged


def test_revenue_records(pipeline):
    db = pipeline.studio.db
    analytics.add_revenue(db, "actual", "youtube", "2027-01-01", "2027-01-31", 12.5, "EUR")
    analytics.add_revenue(db, "actual", "youtube", "2027-02-01", "2027-02-28", 7.5, "eur")
    analytics.add_revenue(db, "actual", "affiliate", "2027-01-01", "2027-01-31", 3, "USD")
    analytics.add_revenue(db, "forecast", "youtube", "2027-03-01", "2027-03-31", 99, "EUR")
    analytics.add_revenue(db, "actual", "youtube", "2027-01-15", "2027-02-15", 1, "EUR")
    r = analytics.revenue_summary(db)
    assert r["actual_by_currency"]["EUR"]["youtube"] == 21.0  # forecast not included
    assert r["actual_by_currency"]["USD"]["affiliate"] == 3.0  # currencies not mixed
    assert r["warnings"] and len(r["forecasts"]) == 1
    with pytest.raises(ValidationFailed):
        analytics.add_revenue(db, "guess", "youtube", "2027-01-01", "2027-01-31", 1, "EUR")


def test_storage_forecast_uses_measured_sizes(settings):
    j = settings.jobs_dir / "x"
    (j / "render").mkdir(parents=True)
    (j / "render" / "final.mp4").write_bytes(b"0" * 1000)
    f = storage.forecast(settings)
    assert f["jobs_measured"] == 1 and f["per_pair_bytes"] == 2000
