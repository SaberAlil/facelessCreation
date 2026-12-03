"""5WKnow Studio API (master prompt V2 §30, §34): overview, operating controls, durable
queue, daily production, schedule, storage, QA, evidence, publishing, analytics, revenue
and reports. Same business logic as the CLI (automation, publishing, analytics …).

All mutations go through the app's guard (loopback host + X-Faceless header). The
publishing authorization switch needs an explicit confirmation phrase."""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import threading
from datetime import UTC, date, datetime
from typing import Any, Literal

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from . import analytics, automation, publishing, qa, reports, storage
from .schedule import slots, today_local
from .util import FacelessError, GateError, ValidationFailed

log = logging.getLogger("faceless")
AUTHORIZE_PHRASE = "I AUTHORIZE LIVE PUBLISHING"


class ControlBody(BaseModel):
    key: Literal["mode", "queue_paused", "emergency_stop", "publish_authorized",
                 "scheduler_enabled"]
    value: str = Field(max_length=20)
    reason: str = Field(default="", max_length=500)
    confirm: str = Field(default="", max_length=80)


class ReviseBody(BaseModel):
    question: str | None = Field(default=None, max_length=300)
    status: str | None = None
    reason: str = Field(min_length=3, max_length=500)


class AcceptBody(BaseModel):
    reason: str = Field(min_length=10, max_length=2000)
    reviewer: str = Field(default="", max_length=80)


class RecordBody(BaseModel):
    url: str = Field(max_length=500)
    remote_id: str = Field(default="", max_length=100)


class ResolveBody(BaseModel):
    uploaded: bool
    url: str = Field(default="", max_length=500)
    remote_id: str = Field(default="", max_length=100)


class RescheduleBody(BaseModel):
    utc: str = Field(max_length=40)


class RevenueBody(BaseModel):
    kind: Literal["actual", "forecast"]
    source: str
    period_start: str
    period_end: str
    amount: float
    currency: str = Field(min_length=3, max_length=3)
    note: str = Field(default="", max_length=500)


def _resources() -> dict[str, Any]:
    from .resources import meminfo_mib, query_gpu
    g = query_gpu()
    load = os.getloadavg() if hasattr(os, "getloadavg") else (None, None, None)
    m = meminfo_mib() or {}
    ram = {"total_mib": m.get("MemTotal"), "available_mib": m.get("MemAvailable")} if m \
        else None
    return {"cpu": {"cores": os.cpu_count(), "load_1m": load[0], "load_5m": load[1]},
            "ram": ram, "gpu": g.__dict__ if g else None}


def attach(app: FastAPI, pl: Any, background: bool) -> None:
    q = automation.make_queue(pl)
    app.state.queue = q
    db = pl.studio.db

    if background:
        _start_background(app, pl, q)

    # ------------------------------------------------------------ overview
    @app.get("/api/studio/overview")
    def overview() -> dict:
        day = today_local(pl.s).isoformat()
        plan = automation.plan_day(pl, day)
        states = [j["state"] for j in pl.studio.list_jobs()]
        reviews = [j for j in pl.studio.list_jobs() if j["state"] in
                   ("RESEARCH_REVIEW", "RENDERED")]
        now = datetime.now(UTC).isoformat(timespec="minutes")
        upcoming = [s for d in (today_local(pl.s),) for s in slots(pl.s, d) if s["utc"] >= now]
        return {
            "date": day, "timezone": pl.s.fivew.timezone, "today": plan,
            "mode": automation.mode(pl, q), "emergency_stop": q.stopped,
            "queue_paused": q.paused, "scheduler_enabled": q.control("scheduler_enabled") == "1",
            "publish_authorized": q.control("publish_authorized") == "1",
            "counts": {"rendered_or_later": sum(s in ("RENDERED", "FINAL_APPROVED", "EXPORTED")
                                                for s in states),
                       "exported": states.count("EXPORTED"),
                       "published": len(publishing.list_all(db, "published")),
                       "pending_reviews": len(reviews)},
            "reviews": [{"id": j["id"], "topic": j["topic"], "state": j["state"]}
                        for j in reviews[:20]],
            "queue": q.counts(),
            "failed_tasks": [{k: t[k] for k in ("id", "type", "error", "error_class")}
                             for t in q.list("failed", 10) + q.list("dead", 10)],
            "reserve": automation.reserve_status(pl), "storage": storage.disk(pl.s),
            "resources": _resources(), "platforms": publishing.connection_status(pl),
            "next_slots": upcoming[:10], "analytics": analytics.summary(db),
            "revenue": analytics.revenue_summary(db)["actual_by_currency"],
        }

    @app.post("/api/studio/control")
    def control(body: ControlBody) -> dict:
        if body.key == "mode":
            automation.set_mode(q, body.value, body.reason)
        else:
            if body.value not in ("0", "1"):
                raise ValidationFailed("value is 0 or 1")
            if body.key == "publish_authorized" and body.value == "1" and \
                    body.confirm != AUTHORIZE_PHRASE:
                raise GateError(f"type '{AUTHORIZE_PHRASE}' to authorize live publishing")
            q.set_control(body.key, body.value, body.reason)
        return {"ok": True}

    # --------------------------------------------------------------- queue
    @app.get("/api/queue")
    def queue_list(status: str | None = None, limit: int = 100, offset: int = 0) -> dict:
        limit = max(1, min(limit, 500))
        return {"items": q.list(status, limit, max(0, offset)), "counts": q.counts()}

    @app.get("/api/queue/{task_id}")
    def queue_task(task_id: str) -> dict:
        return {**q.get(task_id), "log": q.logs(task_id)}

    @app.post("/api/queue/{task_id}/retry")
    def queue_retry(task_id: str) -> dict:
        return q.retry(task_id)

    @app.post("/api/queue/{task_id}/cancel")
    def queue_cancel(task_id: str) -> dict:
        return q.cancel(task_id)

    @app.post("/api/daily/{day}")
    def daily(day: date, dry_run: bool = False, backfill: bool = False) -> dict:
        return automation.enqueue_day(pl, q, day.isoformat(), allow_past=backfill,
                                      dry_run=dry_run)

    @app.get("/api/daily/{day}")
    def daily_plan(day: date) -> dict:
        return automation.plan_day(pl, day.isoformat())

    @app.get("/api/schedule")
    def schedule(day: date | None = None) -> dict:
        d = day or today_local(pl.s)
        return {"date": d.isoformat(), "slots": slots(pl.s, d),
                "missed": publishing.missed(pl), "reserve": automation.reserve_status(pl)}

    # ------------------------------------------------------------- storage
    @app.get("/api/storage")
    def storage_info() -> dict:
        return {"disk": storage.disk(pl.s), "forecast": storage.forecast(pl.s),
                "cleanup_preview": _cleanup(False)}

    def _cleanup(apply: bool) -> dict:
        active = {t["job_id"] for t in q.list("running") if t["job_id"]}
        exported = {j["id"] for j in pl.studio.list_jobs("EXPORTED")}
        return storage.cleanup(pl.s, active, apply=apply, exported_jobs=exported)

    @app.post("/api/storage/cleanup")
    def storage_cleanup(apply: bool = False) -> dict:
        return _cleanup(apply)

    @app.post("/api/storage/backup")
    def storage_backup() -> dict:
        return storage.backup(pl.s)

    # ------------------------------------------------- topics (edit/search)
    @app.get("/api/topics/search")
    def topic_search(text: str = "", category: str | None = None, status: str | None = None,
                     date_from: str | None = None, date_to: str | None = None,
                     limit: int = 50, offset: int = 0) -> dict:
        sql, args = "SELECT * FROM topics WHERE 1=1", []
        if text:
            sql += " AND (question LIKE ? OR subject LIKE ? OR domain LIKE ?)"
            args += [f"%{text}%"] * 3
        for col, val in (("category", category), ("status", status)):
            if val:
                sql += f" AND {col} = ?"
                args.append(val)
        if date_from:
            sql += " AND date >= ?"
            args.append(date_from)
        if date_to:
            sql += " AND date <= ?"
            args.append(date_to)
        total = db.one(sql.replace("SELECT *", "SELECT COUNT(*) AS n", 1), tuple(args))["n"]
        sql += " ORDER BY date, category LIMIT ? OFFSET ?"
        rows = db.all(sql, (*args, max(1, min(limit, 200)), max(0, offset)))
        for r in rows:
            r["revisions"] = json.loads(r["revisions"])
        return {"total": total, "items": rows}

    @app.put("/api/topics/{topic_id}")
    def topic_revise(topic_id: str, body: ReviseBody) -> dict:
        from .topics import revise
        changes = {k: v for k, v in (("question", body.question), ("status", body.status))
                   if v is not None}
        if not changes:
            raise ValidationFailed("nothing to change")
        t = revise(db, topic_id, body.reason, **changes)
        t["revisions"] = json.loads(t["revisions"])
        return t

    @app.get("/api/topics/{topic_id}/score")
    def topic_score(topic_id: str) -> dict:
        from .scoring import score_topic
        from .topics import get_topic
        return score_topic(db, get_topic(db, topic_id))

    @app.get("/api/topics/{topic_id}/duplicates")
    def topic_duplicates(topic_id: str) -> list[dict]:
        from .topics import duplicates, get_topic
        return duplicates(db, get_topic(db, topic_id)["question"], exclude=topic_id)

    # --------------------------------------------------- evidence and QA
    @app.get("/api/jobs/{job_id}/evidence")
    def evidence(job_id: str) -> dict:
        pl.studio.get_job(job_id)
        f = pl.paths(job_id).root / "evidence.json"
        rep = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
        return {"state": pl.evidence_state(job_id), "report": rep}

    @app.post("/api/jobs/{job_id}/evidence")
    def evidence_run(job_id: str) -> dict:
        pl.studio.get_job(job_id)
        return q.enqueue("evidence", {"job_id": job_id}, priority=4)

    @app.post("/api/jobs/{job_id}/evidence/strengthen")
    def evidence_strengthen(job_id: str) -> dict:
        pl.studio.get_job(job_id)
        return pl.strengthen_evidence(job_id)

    @app.post("/api/jobs/{job_id}/evidence/accept")
    def evidence_accept(job_id: str, body: AcceptBody) -> dict:
        return pl.accept_evidence(job_id, body.reason, body.reviewer or None)

    @app.get("/api/quality")
    def quality_list(limit: int = 100) -> list[dict]:
        """Every video (newest first) with its fact-check and QA status."""
        out = []
        for j in sorted(pl.studio.list_jobs(), key=lambda r: r["created"],
                        reverse=True)[:max(1, min(limit, 500))]:
            rep = qa.load(pl, j["id"]) or {}
            try:
                ev = pl.evidence_state(j["id"])["status"] if pl.topic_id(j["id"]) else "n/a"
            except Exception:  # noqa: BLE001 (broken job folder: show it, do not fail)
                ev = "unknown"
            out.append({"id": j["id"], "topic": j["topic"], "state": j["state"],
                        "shape": pl.shape(j["id"]), "evidence": ev,
                        "qa": rep.get("overall", "not_run")})
        return out

    @app.get("/api/jobs/{job_id}/qa")
    def qa_get(job_id: str) -> dict:
        pl.studio.get_job(job_id)
        return qa.load(pl, job_id) or {"overall": "not_run", "checks": []}

    @app.post("/api/jobs/{job_id}/qa")
    def qa_run(job_id: str, deep: bool = False) -> dict:
        pl.studio.get_job(job_id)
        if deep:
            return q.enqueue("qa", {"job_id": job_id}, priority=4)
        return qa.build(pl, job_id, deep=False)

    # ----------------------------------------------------------- publishing
    @app.get("/api/publications")
    def pubs(status: str | None = None) -> dict:
        return {"items": publishing.list_all(db, status), "missed": publishing.missed(pl),
                "platforms": publishing.connection_status(pl),
                "authorized": q.control("publish_authorized") == "1",
                "emergency_stop": q.stopped}

    @app.post("/api/jobs/{job_id}/publications")
    def pubs_plan(job_id: str) -> list[dict]:
        return publishing.plan(pl, job_id)

    @app.post("/api/publications/{pub_id}/run")
    def pubs_run(pub_id: str) -> dict:
        publishing.get(db, pub_id)
        return q.enqueue("publish", {"publication_id": pub_id}, priority=1,
                         idempotency_key=f"publish:{pub_id}:{datetime.now(UTC):%Y%m%d%H%M}")

    @app.post("/api/publications/{pub_id}/record")
    def pubs_record(pub_id: str, body: RecordBody) -> dict:
        return publishing.record_manual(pl, pub_id, body.url, body.remote_id)

    @app.post("/api/publications/{pub_id}/resolve")
    def pubs_resolve(pub_id: str, body: ResolveBody) -> dict:
        return publishing.resolve_check(pl, pub_id, body.uploaded, body.url, body.remote_id)

    @app.post("/api/publications/{pub_id}/reschedule")
    def pubs_reschedule(pub_id: str, body: RescheduleBody) -> dict:
        return publishing.reschedule(pl, pub_id, body.utc)

    # ------------------------------------------------------------ analytics
    @app.get("/api/analytics/summary")
    def an_summary() -> dict:
        return {"analytics": analytics.summary(db), "revenue": analytics.revenue_summary(db)}

    @app.get("/api/analytics/snapshots")
    def an_snapshots(platform: str | None = None, remote_id: str | None = None,
                     limit: int = 200) -> list[dict]:
        return analytics.snapshots(db, platform, remote_id, max(1, min(limit, 2000)))

    @app.post("/api/analytics/import")
    async def an_import(file: UploadFile = File(...)) -> dict:
        data = await file.read(5 * 1024 * 1024 + 1)
        if len(data) > 5 * 1024 * 1024:
            raise FacelessError("file larger than 5 MB")
        rows = analytics.parse_file(file.filename or "", data)
        src = "manual-json" if (file.filename or "").endswith(".json") else "manual-csv"
        return analytics.import_rows(db, rows, src)

    @app.get("/api/analytics/export")
    def an_export(format: Literal["csv", "json"] = "json"):  # noqa: A002
        rows = analytics.snapshots(db, limit=100000)
        if format == "json":
            return rows
        buf = io.StringIO()
        cols = ["platform", "remote_id", "job_id", "observed_at", "period", "period_start",
                "period_end", *analytics.METRICS, "currency"]
        w = csv.DictWriter(buf, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({**{k: r.get(k) for k in cols[:7]}, **r["metrics"]})
        return PlainTextResponse(buf.getvalue(), media_type="text/csv")

    @app.post("/api/revenue")
    def revenue_add(body: RevenueBody) -> dict:
        return analytics.add_revenue(db, body.kind, body.source, body.period_start,
                                     body.period_end, body.amount, body.currency, body.note)

    @app.post("/api/reports/weekly")
    def report_weekly() -> dict:
        return reports.weekly(pl)


def _start_background(app: FastAPI, pl: Any, q: Any) -> None:
    """Durable worker + scheduler threads for the real server. Restart recovery runs
    first (expired leases, uploads with an unknown outcome)."""
    q.recover()
    publishing.reconcile(pl)
    worker = automation.make_worker(pl, q)
    stop = threading.Event()

    def schedule_loop() -> None:
        while not stop.wait(600):
            try:
                if q.control("scheduler_enabled") == "1":
                    automation.scheduler_tick(pl, q)
            except Exception as e:  # noqa: BLE001 (keep the scheduler alive)
                log.warning("scheduler: %s", e)
    threading.Thread(target=worker.loop, daemon=True, name="5wknow-worker").start()
    threading.Thread(target=schedule_loop, daemon=True, name="5wknow-scheduler").start()
    app.state.background_stop = stop
    app.state.queue_worker = worker

    @app.on_event("shutdown")
    def _shutdown() -> None:
        stop.set()
        worker.stop.set()
