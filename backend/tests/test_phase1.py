"""Master prompt V2 Phase 1: topic revisions, pair creation safety, combined evidence
status, storage guard, atomic thumbnails (offline)."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from faceless_studio import storage, thumbnails
from faceless_studio.schemas import Scene, Script, ScriptClaim
from faceless_studio.topics import duplicates, get_topic, import_plan, revise, validate_question
from faceless_studio.util import GateError, ValidationFailed, write_json

CATS = ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]


def _import(pl, tmp_path: Path, day: str = "2026-12-02") -> None:
    f = tmp_path / "topics.json"
    f.write_text(json.dumps({"days": [{"date": day, "topics": [
        {"category": c, "topic_id": f"{day}-{c.lower()}", "domain": "Test", "subject": "s",
         "question": q} for c, q in zip(CATS, [
             "Who discovered the planet Neptune?", "What is a neutron star made of?",
             "Where is the deepest point of the ocean?", "When was the first telescope built?",
             "Why is the sky blue during the day?"], strict=True)]}]}))
    import_plan(pl.studio.db, f)


def test_question_validation_is_shared():
    assert validate_question("  Who   built the  first car? ", "WHO") == \
        "Who built the first car?"
    for bad, cat in [("Who built it", "WHO"), ("What is it?", "WHO"), ("Why?", "WHY")]:
        with pytest.raises(ValidationFailed):
            validate_question(bad, cat)


def test_revision_validates_and_archives_the_old_pair(pipeline, tmp_path):
    pl = pipeline
    _import(pl, tmp_path)
    db = pl.studio.db
    jobs = pl.make_pair("2026-12-02-who")
    with pytest.raises(ValidationFailed, match="start with 'Who'"):
        revise(db, "2026-12-02-who", "reword", question="What is Neptune made of?")
    with pytest.raises(ValidationFailed, match="too similar"):  # near-duplicate of WHEN
        revise(db, "2026-12-02-who", "reword", question="Who built the first telescope?x?")
    t = revise(db, "2026-12-02-who", "clearer", question="Who first spotted Neptune by eye?")
    assert t["research_status"] == "unverified" and t["status"] == "planned"
    assert db.all("SELECT * FROM topic_jobs WHERE topic_id = '2026-12-02-who'") == []
    hist = db.all("SELECT job_id FROM topic_jobs_history WHERE topic_id = '2026-12-02-who'")
    assert {h["job_id"] for h in hist} == set(jobs.values())
    assert all(pl.paths(j).root.is_dir() for j in jobs.values())  # kept, not deleted
    new = pl.make_pair("2026-12-02-who")  # a new pair for the new wording
    assert set(new.values()).isdisjoint(jobs.values())
    assert pl.studio.job_input(new["short"]).topic == "Who first spotted Neptune by eye?"
    # unchanged question: no archiving
    revise(db, "2026-12-02-who", "status only", status="researching")
    assert len(db.all("SELECT * FROM topic_jobs WHERE topic_id = '2026-12-02-who'")) == 2


def test_duplicates_include_produced_videos(pipeline, tmp_path):
    _import(pipeline, tmp_path)
    pipeline.studio.create_job("Why is the sky blue in the daytime?")
    d = duplicates(pipeline.studio.db, "Why is the sky blue during daytime?",
                   exclude="2026-12-02-why")
    assert d and d[0]["kind"] == "video"


def test_concurrent_pair_creation_makes_one_pair(pipeline, tmp_path):
    pl = pipeline
    _import(pl, tmp_path)
    results, errors = [], []

    def go():
        try:
            results.append(pl.make_pair("2026-12-02-what"))
        except Exception as e:  # noqa: BLE001
            errors.append(e)
    threads = [threading.Thread(target=go) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and len({json.dumps(r, sort_keys=True) for r in results}) == 1
    rows = pl.studio.db.all("SELECT * FROM topic_jobs WHERE topic_id = '2026-12-02-what'")
    assert len(rows) == 2
    made = [j for j in pl.studio.list_jobs() if pl.topic_id(j["id"]) == "2026-12-02-what"]
    assert len(made) == 2  # no orphan jobs


def test_failed_pair_step_leaves_no_orphan(pipeline, tmp_path, monkeypatch):
    pl = pipeline
    _import(pl, tmp_path)
    monkeypatch.setattr(pl, "make_long", lambda job_id: (_ for _ in ()).throw(OSError("x")))
    with pytest.raises(OSError):
        pl.make_pair("2026-12-02-where")
    left = [j for j in pl.studio.list_jobs() if pl.topic_id(j["id"]) == "2026-12-02-where"]
    linked = pl.studio.db.all("SELECT job_id FROM topic_jobs")
    assert {j["id"] for j in left} == {r["job_id"] for r in linked}
    # a crash between "job created" and "row written" is cleaned by reconcile_pairs
    ref = {"topic_id": "2026-12-02-why", "extra": {"W": "WHY"}}
    orphan = pl.studio.create_job("Why is the sky blue during the day?", None,
                                  "2026-12-02", ref).id
    assert pl.reconcile_pairs(dry_run=True) == [orphan]
    pl.reconcile_pairs(dry_run=False)
    assert not pl.paths(orphan).root.exists()


def _script(text: str) -> Script:
    return Script(title="Neptune", hook="h", scenes=[Scene(id="s01", narration=text)],
                  claims=[ScriptClaim(id="C1", text=text, source_ids=["A"])])


def test_pair_status_needs_both_current(pipeline, tmp_path, monkeypatch):
    pl = pipeline
    _import(pl, tmp_path)
    jobs = pl.make_pair("2026-12-02-who")
    good = "Johann Galle first saw Neptune in 1846 at the Berlin Observatory."
    research = {"topic": "t", "sources": [
        {"id": "A", "url": "https://a.edu/x", "title": "A", "excerpt": good},
        {"id": "B", "url": "https://b.gov/x", "title": "B", "excerpt": good}]}
    for j in jobs.values():
        write_json(pl.paths(j).research, research)
    monkeypatch.setattr(pl.s.research, "full_text_evidence", False)
    write_json(pl.paths(jobs["short"]).script, _script(good).model_dump())
    write_json(pl.paths(jobs["long"]).script,
               _script("Johann Galle first saw Neptune in 1856 at the Berlin Observatory.")
               .model_dump())
    assert pl.evidence(jobs["short"])["status"] == "verified"
    tid = "2026-12-02-who"
    assert get_topic(pl.studio.db, tid)["research_status"] == "unverified"  # long not checked
    assert pl.evidence(jobs["long"])["status"] == "insufficient"  # 1856 ≠ 1846
    assert get_topic(pl.studio.db, tid)["research_status"] == "insufficient"
    write_json(pl.paths(jobs["long"]).script, _script(good).model_dump())
    assert pl.evidence_state(jobs["long"])["status"] == "stale"  # script changed
    assert pl.topic_evidence_status(tid) == "stale"
    pl.evidence(jobs["long"])
    assert get_topic(pl.studio.db, tid)["research_status"] == "verified"
    # owner acceptance holds only for the exact script it was given for
    write_json(pl.paths(jobs["long"]).script,
               _script("Johann Galle first saw Neptune in 1856 at the Berlin Observatory.")
               .model_dump())
    pl.evidence(jobs["long"])
    with pytest.raises(ValidationFailed):
        pl.accept_evidence(jobs["long"], "ok")
    pl.accept_evidence(jobs["long"], "checked Galle's 1856 date in the observatory log")
    assert pl.topic_evidence_status(tid) == "accepted"
    write_json(pl.paths(jobs["long"]).script, _script(good + " Again.").model_dump())
    assert pl.evidence_state(jobs["long"])["status"] == "stale"


def test_storage_guard_and_cleanup(settings, monkeypatch, tmp_path):
    import shutil
    from collections import namedtuple
    du = namedtuple("du", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda p: du(100 * storage.GB, 98 * storage.GB,
                                                           2.5 * storage.GB))
    with pytest.raises(GateError, match="not enough disk space"):
        storage.require_space(settings, 1.0, "a long video")
    storage.require_space(settings, 0.4, "a short")
    job = settings.jobs_dir / "j1"
    (job / ".export.partial").mkdir(parents=True)
    (job / ".export.partial" / "x").write_bytes(b"1" * 10)
    (job / "render").mkdir()
    (job / "render" / "final.mp4").write_bytes(b"master")
    (job / "render" / "preview.mp4").write_bytes(b"preview")
    plan = storage.cleanup(settings, exported_jobs={"j1"})
    paths = {Path(i["path"]).name for i in plan["items"]}
    assert paths == {".export.partial", "preview.mp4"} and not plan["applied"]
    assert (job / ".export.partial").exists()  # dry run
    assert storage.cleanup(settings, active_jobs={"j1"})["items"] == []  # active: skipped
    storage.cleanup(settings, exported_jobs={"j1"}, apply=True)
    assert (job / "render" / "final.mp4").is_file() and not (job / ".export.partial").exists()


def test_backup_and_restore(pipeline, tmp_path):
    s = pipeline.s
    pipeline.studio.create_job("Backup test topic")
    b = storage.backup(s)
    assert b["integrity_ok"] and "faceless.sqlite3" in b["files"]
    pipeline.studio.create_job("Made after the backup")
    storage.restore(s, Path(b["dir"]))
    from faceless_studio.db import Database
    topics = [r["topic"] for r in Database(s.db_path).all("SELECT topic FROM jobs")]
    assert topics == ["Backup test topic"]


def test_thumbnails_keep_previous_set_when_no_candidate_passes(tmp_path, monkeypatch,
                                                               settings):
    job = tmp_path / "job"
    old = job / "thumbnails"
    old.mkdir(parents=True)
    (old / "thumbnail.jpg").write_bytes(b"previous valid")
    monkeypatch.setattr(thumbnails.remotion, "render_stills", lambda *a, **k: ["FAIL all"])
    sc = Script(title="Neptune", hook="h", scenes=[Scene(id="s01", narration="Neptune.")])
    rep = thumbnails.generate(settings, job, sc, None, "WHO", "Who found Neptune?",
                              "Neptune", use_llm=False)
    assert rep["chosen"] is None and rep["kept_previous"]
    assert (old / "thumbnail.jpg").read_bytes() == b"previous valid"
    assert (job / "thumbnails.rejected" / "thumbnails.json").is_file()


def test_topic_score_is_transparent(pipeline, tmp_path):
    from faceless_studio.scoring import score_topic
    _import(pipeline, tmp_path)
    t = get_topic(pipeline.studio.db, "2026-12-02-why")
    r = score_topic(pipeline.studio.db, t)
    assert set(r["unavailable"]) == {"search_demand", "channel_performance",
                                     "source_reliability"}  # never guessed
    assert 0 < r["score"] <= 1 and r["eligible"]
    revise(pipeline.studio.db, t["topic_id"], "check failed", research_status="insufficient")
    assert not score_topic(pipeline.studio.db, get_topic(pipeline.studio.db,
                                                          t["topic_id"]))["eligible"]
