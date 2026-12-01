"""Durable SQLite task queue (master prompt V2 §9.8, §20).

- Allowlisted task types with validated parameters: nothing executable is stored, only a
  type name and JSON parameters checked by a pydantic model.
- Atomic claiming (``BEGIN IMMEDIATE``), worker leases with heartbeats, and one task per
  job/topic at a time, so two workers never modify the same job.
- Retries with exponential backoff; errors are classified: ``gate`` (a human must act:
  no retry), ``permanent`` (bad input: no retry), ``transient`` and ``bug`` (retried up to
  ``max_attempts``, then ``dead`` = dead-letter queue).
- Idempotency keys: enqueueing the same work twice returns the existing task.
- Restart recovery: a running task whose lease expired is re-queued (or dead-lettered);
  publishing tasks are never retried blindly (``needs_check``, see publishing.py).
- Owner switches in the ``control`` table: queue pause and the global emergency stop.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import socket
import sqlite3
import threading
import time
import traceback
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from .db import Database
from .util import FacelessError, GateError, NotFoundError, ValidationFailed

log = logging.getLogger("faceless")

TERMINAL = ("done", "failed", "dead", "cancelled")


# ------------------------------------------------------------- parameters
class JobParams(BaseModel):
    job_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")


class AdvanceParams(JobParams):
    stop_before_render: bool = False


class TopicParams(BaseModel):
    topic_id: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}-(who|what|where|when|why)$")


class DayParams(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class PublicationParams(BaseModel):
    publication_id: str = Field(pattern=r"^[a-z0-9-]{8,64}$")


class NoParams(BaseModel):
    pass


# type → (parameter model, job/topic key used for exclusivity)
TASK_TYPES: dict[str, type[BaseModel]] = {
    "produce_topic": TopicParams,   # pair, research, both scripts, evidence (stops at review)
    "advance_job": AdvanceParams,   # automatic stages until a human gate (autopilot approves
                                    # only what passes every mandatory check)
    "evidence": JobParams,
    "thumbnails": JobParams,
    "qa": JobParams,
    "export": JobParams,
    "daily": DayParams,             # expands into the day's produce_topic tasks
    "publish": PublicationParams,
    "storage_cleanup": NoParams,
    "backup": NoParams,
}


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(d: datetime) -> str:
    # millisecond precision: leases are compared as strings, whole seconds would delay
    # recovery by up to a second
    return d.isoformat(timespec="milliseconds")


def classify(e: BaseException) -> str:
    if isinstance(e, GateError):
        return "gate"
    if isinstance(e, (ValidationFailed, NotFoundError, ValidationError)):
        return "permanent"
    from .resources import GpuOutOfMemory
    if isinstance(e, (OSError, TimeoutError, GpuOutOfMemory, ConnectionError)):
        return "transient"
    if isinstance(e, FacelessError):
        return "transient" if "timed out" in str(e) or "rate limit" in str(e) else "permanent"
    return "bug"


class Queue:
    def __init__(self, db: Database, max_attempts: int = 3, backoff_s: float = 60.0,
                 lease_s: float = 900.0):
        self.db = db
        self.max_attempts = max_attempts
        self.backoff_s = backoff_s
        self.lease_s = lease_s

    # ------------------------------------------------------------ control
    def control(self, key: str) -> str | None:
        row = self.db.one("SELECT value FROM control WHERE key = ?", (key,))
        return row["value"] if row else None

    def set_control(self, key: str, value: str, reason: str = "") -> None:
        if key not in ("queue_paused", "emergency_stop", "mode", "publish_authorized",
                       "scheduler_enabled"):
            raise ValidationFailed(f"unknown control {key!r}")
        self.db.execute("INSERT INTO control(key, value, updated, reason) VALUES (?,?,?,?) "
                        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
                        "updated = excluded.updated, reason = excluded.reason",
                        (key, value, _iso(_now()), reason))
        self.db.execute("INSERT INTO events(ts, topic_id, kind, detail) VALUES (?,?,?,?)",
                        (_iso(_now()), None, f"control_{key}",
                         json.dumps({"value": value, "reason": reason})))

    @property
    def paused(self) -> bool:
        return self.control("queue_paused") == "1"

    @property
    def stopped(self) -> bool:
        return self.control("emergency_stop") == "1"

    # ------------------------------------------------------------ enqueue
    def enqueue(self, type_: str, params: dict[str, Any], priority: int = 5,
                idempotency_key: str | None = None, depends_on: list[str] | None = None,
                not_before: datetime | None = None, max_attempts: int | None = None) -> dict:
        if type_ not in TASK_TYPES:
            raise ValidationFailed(f"unknown task type {type_!r}")
        p = TASK_TYPES[type_].model_validate(params).model_dump()
        tid = uuid.uuid4().hex[:16]
        now = _now()
        with self.db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if idempotency_key:
                row = c.execute("SELECT * FROM tasks WHERE idempotency_key = ?",
                                (idempotency_key,)).fetchone()
                if row:
                    return _decode(dict(row))
            for d in depends_on or []:
                if not c.execute("SELECT 1 FROM tasks WHERE id = ?", (d,)).fetchone():
                    raise ValidationFailed(f"unknown dependency {d}")
            c.execute(
                "INSERT INTO tasks(id, type, params, job_id, topic_id, status, priority, "
                "idempotency_key, depends_on, attempts, max_attempts, not_before, created) "
                "VALUES (?,?,?,?,?,'queued',?,?,?,0,?,?,?)",
                (tid, type_, json.dumps(p), p.get("job_id"), p.get("topic_id"), priority,
                 idempotency_key, json.dumps(depends_on or []),
                 max_attempts or self.max_attempts, _iso(not_before or now), _iso(now)))
        self.log(tid, "info", f"queued {type_} {json.dumps(p)}")
        return self.get(tid)

    # -------------------------------------------------------------- claim
    def claim(self, worker: str) -> dict | None:
        """Atomically take the next runnable task (priority, then age): not paused or
        stopped, dependencies done, its time come, and no other running task on the same
        job or topic."""
        if self.paused or self.stopped:
            return None
        now = _iso(_now())
        with self.db.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            busy = c.execute("SELECT job_id, topic_id FROM tasks WHERE status = 'running'"
                             ).fetchall()
            busy_jobs = {r["job_id"] for r in busy if r["job_id"]}
            busy_topics = {r["topic_id"] for r in busy if r["topic_id"]}
            rows = c.execute("SELECT * FROM tasks WHERE status = 'queued' AND not_before <= ? "
                             "ORDER BY priority, created LIMIT 200", (now,)).fetchall()
            for r in rows:
                if r["job_id"] and r["job_id"] in busy_jobs or \
                        r["topic_id"] and r["topic_id"] in busy_topics:
                    continue
                deps = json.loads(r["depends_on"])
                if deps:
                    marks = ",".join("?" * len(deps))
                    states = [x[0] for x in c.execute(
                        f"SELECT status FROM tasks WHERE id IN ({marks})", deps)]  # noqa: S608
                    if any(s in ("failed", "dead", "cancelled") for s in states):
                        c.execute("UPDATE tasks SET status='cancelled', finished=?, error=? "
                                  "WHERE id=?", (now, "a dependency did not succeed", r["id"]))
                        continue
                    if len(states) != len(deps) or any(s != "done" for s in states):
                        continue
                lease = _iso(_now() + timedelta(seconds=self.lease_s))
                c.execute("UPDATE tasks SET status='running', attempts=attempts+1, "
                          "lease_owner=?, lease_until=?, started=?, error=NULL, "
                          "error_class=NULL WHERE id=? AND status='queued'",
                          (worker, lease, now, r["id"]))
                return _decode(dict(c.execute("SELECT * FROM tasks WHERE id = ?",
                                              (r["id"],)).fetchone()))
        return None

    def heartbeat(self, task_id: str, worker: str, progress: dict | None = None) -> bool:
        lease = _iso(_now() + timedelta(seconds=self.lease_s))
        n = self.db.execute("UPDATE tasks SET lease_until=?, progress=COALESCE(?, progress) "
                            "WHERE id=? AND status='running' AND lease_owner=?",
                            (lease, json.dumps(progress) if progress else None, task_id,
                             worker))
        return bool(n)

    def finish(self, task_id: str, worker: str, result: Any) -> None:
        self.db.execute("UPDATE tasks SET status='done', finished=?, result=?, progress=NULL, "
                        "lease_owner=NULL, lease_until=NULL WHERE id=? AND lease_owner=?",
                        (_iso(_now()), json.dumps(result, default=str)[:20000], task_id,
                         worker))
        self.log(task_id, "info", "done")

    def fail(self, task_id: str, worker: str, e: BaseException) -> str:
        """Record a failure; returns the new status (queued for a retry, failed, dead)."""
        t = self.get(task_id)
        cls = classify(e)
        msg = f"{type(e).__name__}: {e}"[:2000]
        if t["type"] == "publish" and cls in ("transient", "bug"):
            cls = "gate"  # an upload's outcome must be checked, never blindly retried
        retry = cls in ("transient", "bug") and t["attempts"] < t["max_attempts"] and \
            not t["cancel_requested"]
        if retry:
            delay = self.backoff_s * 2 ** (t["attempts"] - 1)
            status, nb = "queued", _iso(_now() + timedelta(seconds=delay))
        else:
            status = "dead" if cls in ("transient", "bug") else "failed"
            nb = t["not_before"]
        self.db.execute("UPDATE tasks SET status=?, not_before=?, error=?, error_class=?, "
                        "finished=?, progress=NULL, lease_owner=NULL, lease_until=NULL "
                        "WHERE id=? AND lease_owner=?",
                        (status, nb, msg, cls, None if retry else _iso(_now()), task_id,
                         worker))
        self.log(task_id, "error", f"{cls}: {msg}" + (f" (retry at {nb})" if retry else ""))
        return status

    # ------------------------------------------------------- owner actions
    def cancel(self, task_id: str) -> dict:
        t = self.get(task_id)
        if t["status"] == "queued":
            self.db.execute("UPDATE tasks SET status='cancelled', finished=? WHERE id=? AND "
                            "status='queued'", (_iso(_now()), task_id))
        elif t["status"] == "running":  # stages are not interrupted mid-write
            self.db.execute("UPDATE tasks SET cancel_requested=1 WHERE id=?", (task_id,))
        else:
            raise GateError(f"task is {t['status']}: nothing to cancel")
        self.log(task_id, "info", "cancel requested")
        return self.get(task_id)

    def retry(self, task_id: str) -> dict:
        t = self.get(task_id)
        if t["status"] not in ("failed", "dead", "cancelled"):
            raise GateError(f"task is {t['status']}: only failed/dead/cancelled tasks retry")
        if t["type"] == "publish":
            raise GateError("check the upload's real state in the Publishing center first "
                            "(never retried blindly)")
        self.db.execute("UPDATE tasks SET status='queued', attempts=0, not_before=?, "
                        "cancel_requested=0, error=NULL, error_class=NULL, finished=NULL "
                        "WHERE id=?", (_iso(_now()), task_id))
        self.log(task_id, "info", "retry requested by the owner")
        return self.get(task_id)

    def recover(self) -> list[str]:
        """Restart recovery: running tasks whose lease expired (worker crashed or the
        app was stopped) go back to the queue, or to the dead-letter queue when out of
        attempts. Publishing tasks become ``failed`` with class ``lost`` (check first)."""
        now = _iso(_now())
        out = []
        for t in self.db.all("SELECT * FROM tasks WHERE status='running' AND lease_until < ?",
                             (now,)):
            if t["type"] == "publish":
                status = "failed"
            elif t["attempts"] < t["max_attempts"]:
                status = "queued"
            else:
                status = "dead"
            self.db.execute("UPDATE tasks SET status=?, error_class='lost', error=?, "
                            "lease_owner=NULL, lease_until=NULL WHERE id=? AND "
                            "status='running'", (status, "worker lost (lease expired)",
                                                 t["id"]))
            self.log(t["id"], "warning", f"recovered after a lost worker → {status}")
            out.append(t["id"])
        return out

    # ---------------------------------------------------------------- read
    def get(self, task_id: str) -> dict:
        row = self.db.one("SELECT * FROM tasks WHERE id = ?", (task_id,))
        if not row:
            raise NotFoundError(f"no task {task_id}")
        return _decode(row)

    def list(self, status: str | None = None, limit: int = 100, offset: int = 0) -> list[dict]:
        if status:
            rows = self.db.all("SELECT * FROM tasks WHERE status = ? ORDER BY created DESC "
                               "LIMIT ? OFFSET ?", (status, limit, offset))
        else:
            rows = self.db.all("SELECT * FROM tasks ORDER BY created DESC LIMIT ? OFFSET ?",
                               (limit, offset))
        return [_decode(r) for r in rows]

    def counts(self) -> dict[str, int]:
        return {r["status"]: r["n"] for r in self.db.all(
            "SELECT status, COUNT(*) AS n FROM tasks GROUP BY status")}

    def log(self, task_id: str, level: str, message: str) -> None:
        self.db.execute("INSERT INTO task_log(task_id, ts, level, message) VALUES (?,?,?,?)",
                        (task_id, _iso(_now()), level, message[:4000]))

    def logs(self, task_id: str) -> list[dict]:
        return self.db.all("SELECT ts, level, message FROM task_log WHERE task_id = ? "
                           "ORDER BY id", (task_id,))


def _decode(row: dict) -> dict:
    for k in ("params", "result", "progress", "depends_on"):
        if row.get(k):
            with contextlib.suppress(TypeError, json.JSONDecodeError):
                row[k] = json.loads(row[k])
    return row


def worker_name() -> str:
    return f"{socket.gethostname()}:{os.getpid()}:{threading.get_ident() % 100000}"


class QueueWorker:
    """Runs queued tasks with the handlers in ``handlers`` (type → function(params, ctx)).
    One task at a time per worker; a heartbeat thread keeps the lease while it runs."""

    def __init__(self, queue: Queue, handlers: dict[str, Callable[[dict, dict], Any]],
                 name: str | None = None, poll_s: float = 5.0):
        missing = set(handlers) - set(TASK_TYPES)
        if missing:
            raise ValueError(f"handlers for unknown task types: {missing}")
        self.q = queue
        self.handlers = handlers
        self.name = name or worker_name()
        self.poll_s = poll_s
        self.stop = threading.Event()

    def run_once(self) -> dict | None:
        """Claim and run one task; None when nothing is runnable."""
        t = self.q.claim(self.name)
        if t is None:
            return None
        beat_stop = threading.Event()
        progress: dict = {}

        def beat() -> None:
            while not beat_stop.wait(max(1.0, self.q.lease_s / 3)):
                self.q.heartbeat(t["id"], self.name, progress or None)
        hb = threading.Thread(target=beat, daemon=True)
        hb.start()
        ctx = {"task": t, "queue": self.q, "progress": progress, "worker": self.name}
        try:
            handler = self.handlers.get(t["type"])
            if handler is None:
                raise GateError(f"no handler for {t['type']} in this worker")
            res = handler(t["params"], ctx)
            self.q.finish(t["id"], self.name, res)
        except BaseException as e:  # noqa: BLE001 (recorded; the worker keeps running)
            if not isinstance(e, FacelessError):
                log.error("task %s crashed: %s", t["id"], traceback.format_exc())
            self.q.fail(t["id"], self.name, e)
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                raise
        finally:
            beat_stop.set()
        return self.q.get(t["id"])

    def loop(self) -> None:
        self.q.recover()
        while not self.stop.is_set():
            try:
                ran = self.run_once()
            except sqlite3.OperationalError as e:  # database busy: try again shortly
                log.warning("queue: %s", e)
                ran = None
            if ran is None:
                self.stop.wait(self.poll_s)
            else:
                time.sleep(0)  # let other threads run between tasks
