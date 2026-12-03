"""5WKnow Studio API endpoints (V2 §30, §34): real backend behaviour through HTTP."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from faceless_studio.api import create_app
from faceless_studio.topics import import_plan

H = {"X-Faceless": "1"}


@pytest.fixture
def client(settings, tmp_path):
    settings.studio.min_free_gb, settings.studio.short_job_gb = 0.5, 0.01
    settings.studio.long_job_gb = 0.01
    app = create_app(settings)
    f = tmp_path / "plan.json"
    from faceless_studio.schedule import today_local
    day = today_local(settings).isoformat()
    f.write_text(json.dumps({"days": [{"date": day, "topics": [
        {"category": c, "topic_id": f"{day}-{c.lower()}", "domain": "Space", "subject": "s",
         "question": f"{c.title()} test question about {c} stars here?"}
        for c in ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]]}]}))
    import_plan(app.state.pipeline.studio.db, f)
    with TestClient(app) as c:
        c.day = day
        yield c


def test_overview_and_controls(client):
    o = client.get("/api/studio/overview").json()
    assert o["mode"] == "approval" and not o["emergency_stop"] and len(o["today"]["topics"]) == 5
    assert o["storage"]["free_bytes"] > 0 and "cpu" in o["resources"]
    assert client.post("/api/studio/control", json={"key": "mode", "value": "x"},
                       headers=H).status_code == 409
    r = client.post("/api/studio/control", json={"key": "publish_authorized", "value": "1"},
                    headers=H)
    assert r.status_code == 409 and "AUTHORIZE" in r.json()["detail"]
    assert client.post("/api/studio/control", json={"key": "emergency_stop", "value": "1"},
                       headers=H).json()["ok"]
    assert client.get("/api/studio/overview").json()["emergency_stop"]
    assert client.post(f"/api/daily/{client.day}", headers=H).status_code == 409
    # mutations need the guard header
    assert client.post("/api/studio/control", json={"key": "emergency_stop",
                                                    "value": "0"}).status_code == 403


def test_daily_queue_and_schedule(client):
    dry = client.post(f"/api/daily/{client.day}?dry_run=true", headers=H).json()
    assert len(dry["queued"]) == 5 and dry["dry_run"]
    r = client.post(f"/api/daily/{client.day}", headers=H).json()
    tid = r["queued"][0]["task"]
    items = client.get("/api/queue?status=queued").json()
    assert items["counts"] == {"queued": 5}
    assert client.post(f"/api/queue/{tid}/cancel", headers=H).json()["status"] == "cancelled"
    assert client.get(f"/api/queue/{tid}").json()["log"]
    s = client.get("/api/schedule").json()
    assert len(s["slots"]) == 10 and s["reserve"]["target"] == 70


def test_topics_search_and_revise(client):
    r = client.get("/api/topics/search?text=stars&category=WHO").json()
    assert r["total"] == 1
    tid = r["items"][0]["topic_id"]
    bad = client.put(f"/api/topics/{tid}", json={"question": "What?", "reason": "x y z"},
                     headers=H)
    assert bad.status_code == 422
    ok = client.put(f"/api/topics/{tid}", json={"question": "Who first measured starlight?",
                                                "reason": "clearer"}, headers=H).json()
    assert ok["question"] == "Who first measured starlight?" and ok["revisions"]


def test_analytics_import_and_storage(client):
    csv_text = ("platform,remote_id,observed_at,period,views\n"
                "youtube,abc123,2026-12-03T10:00:00+01:00,lifetime,10\n")
    r = client.post("/api/analytics/import", files={"file": ("a.csv", csv_text)}, headers=H)
    assert r.json()["inserted"] == 1
    bad = client.post("/api/analytics/import",
                      files={"file": ("a.csv", csv_text.replace("lifetime", "forever"))},
                      headers=H)
    assert bad.status_code == 422
    assert client.get("/api/analytics/export?format=csv").text.startswith("platform,")
    assert client.get("/api/analytics/summary").json()["analytics"]["youtube"][
        "videos_with_data"] == 1
    assert client.get("/api/quality").json() == []  # no videos yet: empty list, no error
    st = client.get("/api/storage").json()
    assert "forecast" in st and st["cleanup_preview"]["applied"] is False
    assert client.post("/api/storage/backup", headers=H).json()["integrity_ok"]
    assert client.get("/api/publications").json()["platforms"]["tiktok"]["connected"] is False
    rep = client.post("/api/reports/weekly", headers=H).json()
    assert rep["recommendations"][0]["recommendation"].startswith("Keep the current mix")
