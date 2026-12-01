"""Persistent daily preparation and local analytics. Live uploads intentionally unavailable."""
from __future__ import annotations

import json
import shutil
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import BaseModel, Field

from .topics import topics_on
from .util import utcnow


class Metric(BaseModel):
    platform: str
    remote_id: str = Field(min_length=1, max_length=200)
    observed_at: datetime
    views: int | None = Field(default=None, ge=0)
    watch_hours: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    revenue_eur: float | None = Field(default=None, allow_inf_nan=False)


def attach_studio(app, pl, worker):
    db = pl.studio.db
    with db.connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS studio_daily (
          topic_id TEXT PRIMARY KEY REFERENCES topics(topic_id),
          status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
          updated TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS studio_metrics (
          platform TEXT NOT NULL, remote_id TEXT NOT NULL, observed_at TEXT NOT NULL,
          views INTEGER, watch_hours REAL, revenue_eur REAL,
          PRIMARY KEY(platform, remote_id, observed_at)
        );
        """)
        c.execute("UPDATE studio_daily SET status='interrupted' WHERE status IN ('queued','running')")

    @app.get("/api/studio")
    def studio_status():
        now = datetime.now(ZoneInfo("Europe/Rome")).date().isoformat()
        return {
            "date": now,
            "topics": topics_on(db, now),
            "daily": db.all("SELECT * FROM studio_daily ORDER BY updated DESC LIMIT 100"),
            "metrics": db.all("SELECT * FROM studio_metrics ORDER BY observed_at DESC LIMIT 100"),
            "free_bytes": shutil.disk_usage(db.path.parent).free,
            "publishing": {"youtube": "manual export only", "tiktok": "manual export only"},
        }

    @app.post("/api/studio/daily/{day}", status_code=202)
    def prepare_day(day: date):
        rows = topics_on(db, day.isoformat())
        if len(rows) != 5:
            raise HTTPException(400, "Import a valid five-topic day first")
        if shutil.disk_usage(db.path.parent).free < 2 * 1024**3:
            raise HTTPException(409, "Insufficient disk space")
        ids = []
        with db.connect() as c:
            for row in rows:
                tid = row["topic_id"]
                old = c.execute("SELECT status, attempts FROM studio_daily WHERE topic_id=?", (tid,)).fetchone()
                if old and (old["status"] in ("queued", "running", "review", "exported") or old["attempts"] >= 3):
                    continue
                c.execute("""INSERT INTO studio_daily(topic_id,status,updated) VALUES (?,'queued',?)
                    ON CONFLICT(topic_id) DO UPDATE SET status='queued',updated=excluded.updated""",
                    (tid, utcnow()))
                ids.append(tid)

        def run():
            for tid in ids:
                with db.connect() as c:
                    c.execute("UPDATE studio_daily SET status='running',attempts=attempts+1,updated=? WHERE topic_id=?",
                              (utcnow(), tid))
                try:
                    result = pl.produce_topic(tid)
                    status = "review"
                    if all(pl.next_gate(j).done for j in result["jobs"].values()):
                        status = "exported"
                    detail = json.dumps(result)
                except Exception as exc:
                    status, detail = "failed", json.dumps({"error": type(exc).__name__})
                db.execute("UPDATE studio_daily SET status=?,updated=?,detail=? WHERE topic_id=?",
                           (status, utcnow(), detail, tid))
            return {"topics": ids}

        return worker.submit(None, "studio daily preparation", run)

    @app.post("/api/studio/metrics")
    def import_metric(metric: Metric):
        if metric.platform not in ("youtube", "tiktok"):
            raise HTTPException(400, "Unsupported platform")
        if metric.observed_at.utcoffset() is None:
            raise HTTPException(400, "Timestamp must include a timezone")
        db.execute("""INSERT INTO studio_metrics VALUES (?,?,?,?,?,?)
            ON CONFLICT(platform,remote_id,observed_at) DO UPDATE SET
            views=excluded.views,watch_hours=excluded.watch_hours,revenue_eur=excluded.revenue_eur""",
            (metric.platform, metric.remote_id, metric.observed_at.isoformat(),
             metric.views, metric.watch_hours, metric.revenue_eur))
        return {"saved": True}
