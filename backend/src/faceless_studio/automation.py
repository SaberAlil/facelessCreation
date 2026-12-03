"""Daily orchestration, operating modes, autopilot rules and the scheduler tick
(master prompt V2 §20-22). Everything runs through the durable queue (taskqueue.py) and
reuses the pipeline's stages; there is no second production pipeline.

Operating modes (``control`` table, default from ``studio.mode``):
- ``manual``: nothing is scheduled automatically; the owner starts every step.
- ``approval`` (default): topics are prepared automatically up to each human review gate.
- ``autopilot``: review gates are passed automatically **only** when every mandatory check
  passed with no human-review item (evidence verified from two independent sites for the
  current script, programmatic visuals only, aligned captions, QA "pass"). Anything else
  stops at the gate for the owner. Autopilot never publishes: that needs the separate
  publishing authorization.
The emergency stop halts claiming, scheduling and publishing until the owner clears it.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import date, datetime
from typing import Any

from . import publishing, qa, storage
from .schedule import production_dates, slots
from .taskqueue import Queue, QueueWorker
from .topics import topics_on
from .util import GateError

log = logging.getLogger("faceless")
AUTOPILOT = "autopilot"


def make_queue(pl: Any) -> Queue:
    st = pl.s.studio
    return Queue(pl.studio.db, st.task_max_attempts, st.task_backoff_s, st.task_lease_s)


def mode(pl: Any, q: Queue) -> str:
    return q.control("mode") or pl.s.studio.mode


def set_mode(q: Queue, value: str, reason: str = "") -> None:
    if value not in ("manual", "approval", "autopilot"):
        raise GateError("mode is manual, approval or autopilot")
    q.set_control("mode", value, reason)


def _qhash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:10]


# ---------------------------------------------------------------- daily
def plan_day(pl: Any, day: str) -> dict[str, Any]:
    """What producing ``day`` involves now (read-only; used by --dry-run and the UI)."""
    topics = topics_on(pl.studio.db, day)
    jobs: dict[str, dict[str, str]] = {}
    for r in pl.studio.db.all("SELECT topic_id, format, job_id FROM topic_jobs "
                              "WHERE topic_id LIKE ?", (f"{day}%",)):
        jobs.setdefault(r["topic_id"], {})[r["format"]] = r["job_id"]
    out = []
    for t in topics:
        j = jobs.get(t["topic_id"], {})
        states = {f: pl.studio.get_job(jid)["state"] for f, jid in j.items()}
        if t["status"] == "blocked":
            action = "blocked (owner decision needed)"
        elif len(states) == 2 and all(s == "EXPORTED" for s in states.values()):
            action = "done"
        elif j:
            action = "continue (jobs exist)"
        else:
            action = "produce (research, scripts, evidence)"
        out.append({"topic_id": t["topic_id"], "category": t["category"],
                    "question": t["question"], "status": t["status"],
                    "research_status": t["research_status"], "jobs": j, "states": states,
                    "action": action})
    fc = storage.forecast(pl.s)
    return {"date": day, "topics": out, "complete_day": len(topics) == 5,
            "slots": slots(pl.s, date.fromisoformat(day)),
            "storage": {"pairs_that_fit": fc["pairs_that_fit"],
                        "enough_for_day": fc["pairs_that_fit"] >= 5}}


def enqueue_day(pl: Any, q: Queue, day: str, allow_past: bool = False,
                dry_run: bool = False) -> dict[str, Any]:
    """Queue the day's five topics (idempotent: re-running adds nothing new).

    Past dates are refused unless the owner explicitly asks (``allow_past``): missed days
    are never backfilled automatically."""
    if q.stopped:
        raise GateError("emergency stop is on")
    from .schedule import today_local
    today = today_local(pl.s)
    if date.fromisoformat(day) < today and not (allow_past or pl.s.studio.backfill_missed):
        raise GateError(f"{day} is in the past: missed days are not produced automatically",
                        hint="pass --backfill to produce it anyway")
    p = plan_day(pl, day)
    if not p["complete_day"]:
        raise GateError(f"{day} does not have five topics in the plan")
    queued = []
    for t in p["topics"]:
        if t["action"].startswith(("done", "blocked")):
            continue
        key = f"produce:{t['topic_id']}:{_qhash(t['question'])}"
        if dry_run:
            queued.append({"topic_id": t["topic_id"], "would_queue": "produce_topic"})
            continue
        task = q.enqueue("produce_topic", {"topic_id": t["topic_id"]}, priority=3,
                         idempotency_key=key)
        queued.append({"topic_id": t["topic_id"], "task": task["id"],
                       "status": task["status"]})
    return {**p, "queued": queued, "dry_run": dry_run}


# ------------------------------------------------------------ autopilot
def autopilot_step(pl: Any, job_id: str) -> str | None:
    """Pass the job's current review gate if every mandatory check allows it; returns
    what was approved, or None (the owner must act)."""
    gate = pl.next_gate(job_id)
    st = gate.state.value
    if st == "RESEARCH_REVIEW":
        ev = pl.evidence_state(job_id)
        if ev["status"] in ("missing", "stale"):
            pl.evidence(job_id)
            ev = pl.evidence_state(job_id)
        if ev["status"] != "verified":  # owner-accepted evidence still needs the owner
            return None
        pl.approve_script(job_id, "autopilot", acknowledge_flags=False,
                          notes="autopilot: evidence verified (2 independent sites)")
        return "script"
    if st == "SCRIPT_APPROVED" and "rights review" in gate.reason:
        m = pl.manifest(job_id)
        if not m or not all(a.provider.startswith(("scene:", "procedural")) for a in m.scenes):
            return None  # photos/stock/AI images: a human checks rights and relevance
        from .schemas import RightsStatus
        pl.set_rights(job_id, None, RightsStatus.CONFIRMED)
        pl.approve_assets(job_id, "autopilot", "autopilot: programmatic visuals only")
        return "assets"
    if st == "RENDERED":
        try:
            pl.thumbnails(job_id)
        except Exception as e:  # noqa: BLE001
            log.warning("thumbnails for %s: %s", job_id, e)
        rep = qa.build(pl, job_id, deep=True)
        # the package is made after this approval: judge every other check now. A hard
        # check that failed or did not run, or any open human-review item, stops here
        # (today that includes the semantic fact check, which no local tool can do).
        pre = [c for c in rep["checks"] if c["group"] != "packaging"]
        if any(c["level"] in ("hard", "review") and c["status"] != "pass" for c in pre):
            return None
        pl.approve_final(job_id, "autopilot", "autopilot: QA passed before export")
        return "final"
    return None


# -------------------------------------------------------------- handlers
def handlers(pl: Any, q: Queue) -> dict[str, Any]:
    def produce_topic(p: dict, ctx: dict) -> dict:
        res = pl.produce_topic(p["topic_id"])
        follow = []
        if mode(pl, q) == AUTOPILOT or pl.s.studio.one_click:
            for jid in res["jobs"].values():
                sh = pl.script_hash(jid) or "none"
                t = q.enqueue("advance_job", {"job_id": jid}, priority=4,
                              idempotency_key=f"advance:{jid}:{sh}")
                follow.append(t["id"])
        return {**res, "follow_up": follow}

    def advance_job(p: dict, ctx: dict) -> dict:
        jid = p["job_id"]
        approved = []
        if pl.s.studio.one_click and mode(pl, q) != AUTOPILOT:
            try:  # up to the finished video; the owner confirms it
                gate = pl.auto(jid)
                return {"state": gate.state.value, "reason": gate.reason}
            except GateError as e:  # needs the owner: shown on the video's page
                return {"state": pl.effective_state(jid).value, "reason": str(e)}
        for _ in range(8):
            gate = pl.advance(jid, stop_before_render=p.get("stop_before_render", False))
            if gate.done or mode(pl, q) != AUTOPILOT:
                break
            what = autopilot_step(pl, jid)
            if not what:
                break
            approved.append(what)
        gate = pl.next_gate(jid)
        if gate.done:
            qa.build(pl, jid, deep=False)
        return {"state": gate.state.value, "reason": gate.reason, "auto_approved": approved}

    def qa_task(p: dict, ctx: dict) -> dict:
        r = qa.build(pl, p["job_id"], deep=True)
        return {"overall": r["overall"], "hard": r["hard_failures"], "review": r["review_items"]}

    def daily(p: dict, ctx: dict) -> dict:
        r = enqueue_day(pl, q, p["date"])
        return {"queued": r["queued"]}

    def publish(p: dict, ctx: dict) -> dict:
        r = publishing.run(pl, p["publication_id"], q)
        return {"status": r["status"]}

    def cleanup(p: dict, ctx: dict) -> dict:
        active = {t["job_id"] for t in q.list("running") if t["job_id"]}
        exported = {j["id"] for j in pl.studio.list_jobs("EXPORTED")}
        r = storage.cleanup(pl.s, active, apply=True, exported_jobs=exported)
        return {"removed": len(r["items"]), "bytes": r["bytes"]}

    return {
        "produce_topic": produce_topic,
        "advance_job": advance_job,
        "evidence": lambda p, c: {"status": pl.evidence(p["job_id"])["status"]},
        "thumbnails": lambda p, c: {"chosen": pl.thumbnails(p["job_id"]).get("chosen")},
        "qa": qa_task,
        "export": lambda p, c: {"stage": pl.export(p["job_id"]).stage},
        "daily": daily,
        "publish": publish,
        "storage_cleanup": cleanup,
        "backup": lambda p, c: storage.backup(pl.s),
    }


def make_worker(pl: Any, q: Queue | None = None) -> QueueWorker:
    q = q or make_queue(pl)
    return QueueWorker(q, handlers(pl, q), poll_s=pl.s.studio.worker_poll_s)


# ------------------------------------------------------------- scheduler
def scheduler_tick(pl: Any, q: Queue, now: datetime | None = None) -> dict[str, Any]:
    """Keep the reserve: queue the 'daily' task of today and the next reserve days, as far
    as the disk allows. Manual mode and the emergency stop do nothing. Idempotent."""
    m = mode(pl, q)
    if q.stopped:
        return {"skipped": "emergency stop"}
    if m == "manual":
        return {"skipped": "manual mode"}
    fc = storage.forecast(pl.s)
    days = production_dates(pl.s, now, fc["days_that_fit"])
    queued = []
    for d in days:
        if len(topics_on(pl.studio.db, d.isoformat())) != 5:
            continue
        t = q.enqueue("daily", {"date": d.isoformat()}, priority=2,
                      idempotency_key=f"daily:{d.isoformat()}")
        queued.append({"date": d.isoformat(), "task": t["id"], "status": t["status"]})
    return {"mode": m, "dates": [d.isoformat() for d in days], "queued": queued,
            "limited_by_disk": fc["days_that_fit"] < pl.s.studio.reserve_days}


def reserve_status(pl: Any, now: datetime | None = None) -> dict[str, Any]:
    from datetime import timedelta

    from .schedule import today_local
    start = today_local(pl.s, now)
    days = []
    for i in range(pl.s.studio.reserve_days):
        d = (start + timedelta(days=i)).isoformat()
        ready = 0
        for r in pl.studio.db.all("SELECT job_id FROM topic_jobs WHERE topic_id LIKE ?",
                                  (f"{d}%",)):
            if pl.studio.get_job(r["job_id"])["state"] == "EXPORTED":
                ready += 1
        days.append({"date": d, "masters_ready": ready, "masters_needed": 10})
    fc = storage.forecast(pl.s)
    return {"days": days, "ready": sum(x["masters_ready"] for x in days),
            "target": 10 * pl.s.studio.reserve_days, "disk": fc}
