"""Scripts, sources and photos prepared in advance (prepared.py), and the longer limit of
new long videos."""

from __future__ import annotations

from faceless_studio import one_click, prepared
from faceless_studio.providers.commons import CommonsPhoto
from faceless_studio.schemas import Research, Source
from faceless_studio.util import FacelessError, write_json

Q = "Why is the sky blue?"
DATA = {"question": Q, "sources": [
    {"id": "P1", "url": "https://en.wikipedia.org/wiki/Sky", "title": "Sky"},
    {"id": "P2", "url": "https://blog.example.com/sky"},
    {"id": "P3", "url": "https://gone.example.com/"}],
    "long": {"title": "Why Is the Sky Blue?", "answer": "Air scatters blue light.", "scenes": [
        {"say": "The sky looks blue on a clear day."},
        {"say": "Air scatters blue light.", "photo": "File:Sky.jpg", "label": "The sky"}]}}


def test_only_for_the_same_question(tmp_path):
    write_json(tmp_path / "prepared" / "2026-12-04-why.json", DATA)
    assert prepared.load(tmp_path, "2026-12-04-why", Q)["question"] == Q
    assert prepared.load(tmp_path, "2026-12-04-why", "Another question?") is None
    assert prepared.load(tmp_path, "2026-12-05-why", Q) is None
    assert prepared.load(tmp_path, None, Q) is None


def test_sources_are_read_and_unknown_sites_marked():
    def fetch(url, sid, topic="", max_chars=0):
        if "gone" in url:
            raise FacelessError("not there")
        return Source(id=sid, url=url, title="x", excerpt="Air scatters blue light.")
    r = prepared.research(DATA, Q, 4000, fetch)
    assert [s.id for s in r.sources] == ["P1", "P2"]
    assert not r.sources[0].notes.startswith("WEB:") and r.sources[1].notes.startswith("WEB:")


def test_script_counts_as_written_by_a_person(pipeline):
    j = pipeline.studio.create_job(Q, None, None, None).id
    sc = prepared.script(DATA, "long", Research())
    assert [s.claim_ids for s in sc.scenes] == [["C1"], ["C2"]]
    assert prepared.script(DATA, "short", Research()) is None
    pipeline.draft(j, script=sc)
    assert pipeline.script(j).provider == prepared.PROVIDER
    assert not one_click._written_by_model(pipeline, j)


def test_photos_follow_their_sentence_and_licence(pipeline, monkeypatch):
    j = pipeline.studio.create_job(Q, None, None, None).id
    sc = prepared.script(DATA, "long", Research())
    free = [True]
    monkeypatch.setattr(prepared, "PAUSE_S", 0)
    monkeypatch.setattr(prepared.commons, "file_photo", lambda t, *_a: CommonsPhoto(
        t, "https://commons.wikimedia.org/x", "https://upload.wikimedia.org/x.jpg", 1920, 1080,
        "CC0", "", "Ann", False, "the sky") if free[0] else None)

    def download(_p, dest):
        from faceless_studio.util import run
        dest.parent.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=blue:s=1920x1080", "-frames:v", "1",
             str(dest)], timeout=30)
        return dest
    monkeypatch.setattr(prepared.commons, "download", download)
    monkeypatch.setattr("faceless_studio.photos.person_ok", lambda *_a: (True, ""))
    from faceless_studio import photos
    p = pipeline.paths(j)
    prepared.add_photos(pipeline.s, pipeline.studio.db, p, sc, DATA, "long")
    assert list(photos.load(p)) == ["s02"] and photos.load(p)["s02"]["label"] == "The sky"
    sc.scenes[1].narration = "Air scatters green light."  # changed since: the photo is not put
    photos.save(p, {})
    prepared.add_photos(pipeline.s, pipeline.studio.db, p, sc, DATA, "long")
    assert photos.load(p) == {}
    sc.scenes[1].narration, free[0] = "Air scatters blue light.", False
    prepared.add_photos(pipeline.s, pipeline.studio.db, p, sc, DATA, "long")
    assert photos.load(p) == {}


def test_new_long_videos_last_8_to_10_minutes(pipeline):
    old = pipeline.studio.create_job(Q, None, None, None).id
    new = pipeline.studio.create_job(Q + " Again", None, None, None).id
    for j in (old, new):
        pipeline.make_long(j)
    f = pipeline.paths(new).root / "options.json"
    write_json(f, {**pipeline._stored_options(new), "min_s": 480.0})
    assert pipeline.settings_for(old).duration_gate().min_s == 360
    g = pipeline.settings_for(new).duration_gate()
    assert (g.min_s, g.target_s, g.max_s) == (480, 540, 600)
    assert pipeline.settings_for(new).script.target_words_min == 1200
    assert pipeline.s.fivew.long.min_s == 360  # the studio's own settings are untouched
