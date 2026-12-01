"""Acceptance D (V2 §37): a worker *process* is killed (SIGKILL) mid-task; after its lease
expires a new worker recovers the task, runs it once more and nothing is duplicated."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import textwrap
import time

from faceless_studio.db import Database
from faceless_studio.taskqueue import Queue, QueueWorker

CHILD = textwrap.dedent("""
    import sys, time
    from pathlib import Path
    from faceless_studio.db import Database
    from faceless_studio.taskqueue import Queue, QueueWorker
    db = Database(Path(sys.argv[1]))
    q = Queue(db, lease_s=2)
    def slow(p, ctx):
        Path(sys.argv[2]).write_text("started")
        time.sleep(60)  # killed long before this ends
    QueueWorker(q, {"qa": slow}, name="victim").run_once()
""")


def test_killed_worker_is_recovered_without_duplicates(tmp_path):
    db_path = tmp_path / "db.sqlite3"
    marker = tmp_path / "started"
    db = Database(db_path)
    q = Queue(db, lease_s=2, backoff_s=1)
    t = q.enqueue("qa", {"job_id": "job-crash"}, idempotency_key="once")
    script = tmp_path / "child.py"
    script.write_text(CHILD)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    child = subprocess.Popen([sys.executable, str(script), str(db_path), str(marker)], env=env)
    deadline = time.monotonic() + 30
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert marker.exists(), "the child never started the task"
    assert q.get(t["id"])["status"] == "running" and q.get(t["id"])["lease_owner"] == "victim"
    child.send_signal(signal.SIGKILL)
    child.wait(10)
    # restart: nothing is recovered while the lease is still valid …
    time.sleep(2.5)
    # … and once it expired the task goes back to the queue (not duplicated)
    assert q.recover() == [t["id"]]
    assert q.enqueue("qa", {"job_id": "job-crash"}, idempotency_key="once")["id"] == t["id"]
    runs = []
    w = QueueWorker(q, {"qa": lambda p, c: runs.append(p["job_id"]) or {"ok": True}}, name="new")
    done = w.run_once()
    assert done["status"] == "done" and done["attempts"] == 2 and runs == ["job-crash"]
    assert w.run_once() is None  # nothing left, nothing ran twice
    log = [x["message"] for x in q.logs(t["id"])]
    assert any("recovered" in m for m in log) and json.loads(json.dumps(log))
