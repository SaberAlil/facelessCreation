"""Licensed real photos in animated long videos (opt-in): relevance, ambiguity, people,
owner choices, rights review. Offline: Commons, Wikipedia and face checks are faked."""

from __future__ import annotations

import pytest
from conftest import needs_ffmpeg

from faceless_studio import photos
from faceless_studio.providers import commons
from faceless_studio.providers.commons import CommonsPhoto
from faceless_studio.schemas import RightsStatus, Scene, Script
from faceless_studio.util import FacelessError, run, write_json


def photo(title: str, desc: str = "", year: str = "", w: int = 2400, h: int = 1600):
    return CommonsPhoto(title=f"File:{title}.jpg", page_url="https://commons.wikimedia.org/x",
                        image_url="https://upload.wikimedia.org/x.jpg", width=w, height=h,
                        license="CC BY 3.0", license_url="", artist="A. Photographer",
                        attribution_required=True, description=desc, year=year)


def test_names_in_scenes():
    sc = Script(title="Malls", hook="h", scenes=[
        Scene(id="a", narration="In Minnesota, Victor Gruen designed Southdale Center."),
        Scene(id="b", narration="Gruen disliked what followed World War II.")])
    v = photos.vocabulary(sc, ["Shopping mall", "Mall of America"])
    assert v == ["Victor Gruen", "Southdale Center", "Mall of America"]  # no event, no noun
    assert photos.named_in("Then Gruen left.", v) == ["Victor Gruen"]
    assert photos.named_in("The center of town.", v) == []  # generic words identify nothing
    assert photos.entities("On Monday November came.") == []


def test_label_is_what_the_file_says():
    assert photos.label_of(photo("Marie Curie c. 1920s"), "Marie Curie") == "Marie Curie c. 1920s"
    assert photos.label_of(photo("2009-0611-003-Southdale", year="2009"), "Southdale Center") \
        == "Southdale, 2009"
    long = photos.label_of(photo("19191125 A New Physics Based on Einstein - The New York Times "
                                 "front section"), "Albert Einstein")
    assert long.startswith("A New Physics Based on Einstein") and len(long) <= 61
    assert photos.label_of(photo("Royal Society (Great Britain)-2"), "Royal Society") == \
        "Royal Society (Great Britain)"
    assert photos.label_of(photo("Chandra image of Cygnus X-1"), "Cygnus X-1") == \
        "Chandra image of Cygnus X-1"  # a different object without its number
    assert photos.entities("The first was Cygnus X-1.") == ["Cygnus X-1"]
    assert photos.label_of(photo("IMG 1234"), "Southdale Center") == ""  # no claim


def test_same_name_elsewhere_is_refused(settings, monkeypatch):
    """"Northland Mall" in Illinois is not the one the script is about."""
    sc = Scene(id="a", narration="Northland Mall by Victor Gruen.")
    wrong = photo("Aloha Shack, Northland Mall, Sterling, Illinois")
    right = photo("Northland Mall", "Designed by Victor Gruen in Michigan")
    monkeypatch.setattr(commons, "search", lambda *a, **k: [wrong, right])
    monkeypatch.setattr(commons, "article_photos", lambda *a, **k: [wrong])
    monkeypatch.setattr(photos, "article_text", lambda t: "A mall in Sterling, Illinois.")
    found = photos._candidates(settings, sc, "Northland Mall", [], set(), {},
                               ["Northland Mall", "Victor Gruen"])
    assert found == [right]
    # words you type yourself are not filtered: you judge the result
    assert wrong in photos._candidates(settings, sc, "Northland Mall", [], set(), {}, None)


def test_only_historical_portraits_of_one_person(settings, monkeypatch, tmp_path):
    f = tmp_path / "p.jpg"
    monkeypatch.setattr(photos, "person_in_foreground", lambda s, p: "face 300 px tall")
    monkeypatch.setattr(photos, "main_faces", lambda s, p: 1)

    def ok(entity, text, year):
        return photos.person_ok(settings, f, entity, text, lambda n: year)[0]
    assert ok("Marie Curie", "Marie Curie 1920", 1934)
    assert not ok("Taylor Swift", "Taylor Swift 2024", None)       # living / unknown
    assert not ok("Some Person", "Some Person", 2025)              # died recently
    assert not ok("Marie Curie", "A crowd in Paris", 1934)         # not named in the photo
    monkeypatch.setattr(photos, "main_faces", lambda s, p: 4)
    assert not ok("Marie Curie", "Marie Curie and others", 1934)   # several people
    monkeypatch.setattr(photos, "person_in_foreground", lambda s, p: "")
    assert ok("Southdale Center", "Southdale Center", None)        # nobody recognisable


def test_death_year_from_the_article():
    def d(text):
        return photos.death_year("X", lambda t: text)
    assert d("Marie Curie (French: [x]; 7 November 1867 – 4 July 1934) was a physicist") == 1934
    assert d("Taylor Swift (born December 13, 1989) is an American singer") is None
    assert d("Southdale Center is a mall opened in 1956.") is None


LINES = ["What was the first mall in the world?", "Victor Gruen planned Southdale Center there.",
         "Southdale Center opened with many shops.", "People loved the new place very much.",
         "Southdale changed how people shop.", "And that is the answer to it."]


@pytest.fixture
def job(pipeline, monkeypatch, tmp_path):
    pl = pipeline
    j = pl.studio.create_job("What was the first mall?", calendar_ref={"extra": {"W": "WHAT"}}).id
    write_json(pl.paths(j).root / "options.json",
               {"visuals": "animated", "format": "why", "shape": "long"})
    write_json(pl.paths(j).research, {"topic": "t", "sources": []})
    write_json(pl.paths(j).script, Script(title="First mall", hook="h", scenes=[
        Scene(id=f"s{i}", narration=t) for i, t in enumerate(LINES, 1)]).model_dump())
    n = {"i": 0}
    # the generated pictures all look alike (test_one_click.py tests this check)
    monkeypatch.setattr(photos, "weak_picture", lambda *a, **k: "")

    def download(p, dest):
        n["i"] += 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
             f"testsrc2=size=1920x1280:rate={n['i']}", "-vf", f"hue=h={n['i'] * 40}",
             "-frames:v", "1", str(dest)], timeout=30)
        return dest
    monkeypatch.setattr(commons, "download", download)
    monkeypatch.setattr(commons, "article_photos", lambda *a, **k: [])
    monkeypatch.setattr(commons, "search", lambda q, *a, **k: [
        photo(f"Southdale Center {i}", "by Victor Gruen", "2009") for i in range(5)]
        if "Southdale" in q else [])
    monkeypatch.setattr(photos, "article_text", lambda t: "")
    monkeypatch.setattr(photos, "person_in_foreground", lambda s, p: "")
    monkeypatch.setattr(pl, "approval_valid", lambda job_id, kind: kind == "script")
    return pl, j


@needs_ffmpeg
def test_photos_are_opt_in_and_never_adjacent(job):
    pl, j = job
    pl.assets(j)
    assert all(a.kind == "procedural" for a in pl.manifest(j).scenes)  # off by default
    before = pl.assets_input_hash(j)
    pl.set_job_options(j, photos=True)
    assert pl.assets_input_hash(j) != before
    pl.assets(j)
    m = pl.manifest(j)
    shown = [a.scene_id for a in m.scenes if a.kind == "image"]
    assert shown == ["s2", "s5"]  # 40 % of 6; not s3 (next to s2), question or answer
    a = m.scenes[1]
    assert a.graphic["type"] == "ImageReveal" and a.graphic["props"]["layout"] == "full"
    assert a.graphic["props"]["caption"] == "Southdale Center 0, 2009"
    assert "CC BY 3.0" in a.graphic["props"]["credit"] and a.attribution
    assert a.rights == RightsStatus.UNREVIEWED  # the owner reviews every photo
    assert len({x.sha256 for x in m.scenes if x.kind == "image"}) == 2  # no photo twice
    plan = pl.scene_plan(j)
    assert plan.scenes[1].type == "ImageReveal" and "credited real photos" in \
        plan.disclosure.reason
    pl.set_job_options(j, photos=False)
    pl.assets(j)
    assert all(x.kind == "procedural" for x in pl.manifest(j).scenes)


@needs_ffmpeg
def test_owner_choices_survive_a_repick(job, monkeypatch):
    pl, j = job
    pl.set_job_options(j, photos=True)
    pl.assets(j)
    first = pl.manifest(j).scenes[1].sha256
    pl.photo_change(j, "s2", "edit", label="Southdale, Edina", highlight=[0.25, 0.6])
    p = pl.manifest(j).scenes[1].graphic["props"]
    assert p["caption"] == "Southdale, Edina" and p["highlight"] == [0.25, 0.6]
    pl.photo_change(j, "s5", "remove")
    assert pl.manifest(j).scenes[4].kind == "procedural"
    photos.drop_automatic(pl.paths(j))
    pl.assets(j)
    m = pl.manifest(j)
    assert m.scenes[1].sha256 == first and m.scenes[1].graphic["props"]["highlight"]
    assert m.scenes[4].kind == "procedural"  # "no photo here" is remembered
    pl.photo_change(j, "s2", "photo")
    assert pl.manifest(j).scenes[1].sha256 != first  # another photo
    with pytest.raises(FacelessError, match="real photos only"):
        pl.scene_picture(j, "s2", "ai")
    with pytest.raises(FacelessError, match="stay animated"):
        pl.photo_change(j, "s1", "search", query="Southdale Center")
    # the narration changes → the photo no longer belongs to the scene
    sc = pl.require_script(j)
    sc.scenes[1].narration = "It opened with a fountain inside."
    write_json(pl.paths(j).script, sc.model_dump())
    pl.assets(j)
    assert pl.manifest(j).scenes[1].kind == "procedural"


@needs_ffmpeg
def test_shorts_get_a_few_only(job, monkeypatch):
    pl, j = job
    f = pl.paths(j).root / "options.json"
    write_json(f, {"visuals": "animated", "format": "why", "shape": "short", "photos": True})
    lines = ["What was the first mall?"] + [
        x for k in range(8) for x in (f"Victor Gruen gave Southdale Center shop {k}.",
                                      "People loved the place very much.")] + ["The answer."]
    write_json(pl.paths(j).script, Script(title="First mall", hook="h", scenes=[
        Scene(id=f"s{i}", narration=t) for i, t in enumerate(lines, 1)]).model_dump())
    pl.assets(j)
    shown = [a for a in pl.manifest(j).scenes if a.kind == "image"]
    assert len(shown) == photos.MAX_SHORT
    # a landscape photo in a vertical video is shown whole, never cropped to 9:16
    assert all(a.graphic["props"]["layout"] == "print" for a in shown)


@needs_ffmpeg
def test_editing_one_photo_does_not_search_again(job, monkeypatch):
    pl, j = job
    pl.set_job_options(j, photos=True)
    pl.assets(j)
    monkeypatch.setattr(commons, "search", lambda *a, **k: pytest.fail("searched again"))
    monkeypatch.setattr(pl, "_article_photos", lambda job_id: pytest.fail("read again"))
    pl.photo_change(j, "s2", "edit", label="Southdale", highlight=None)
    pl.photo_change(j, "s2", "remove")
    assert [a.scene_id for a in pl.manifest(j).scenes if a.kind == "image"] == ["s5"]


def test_only_for_animated_videos(pipeline):
    j = pipeline.studio.create_job("A short video topic").id
    with pytest.raises(FacelessError, match="animated videos"):
        pipeline.set_job_options(j, photos=True)


def test_subject_photos_fit_the_scene():
    """Scenes without names show the video's subject, only when the photo says so."""
    sub = "tropical rainforests"
    walk = photo("Taman Negara canopy walkway", "A tropical rainforest in Malaysia")
    plain = photo("Khao Sok tropical rainforest")
    other = photo("Oak canopy in England", "A temperate forest")
    own = photo("Deforestation by logging", "Bolivia")
    pool = [plain, walk, other, own]

    def found(text):
        return photos.subject_candidates(Scene(id="a", narration=text), sub, [own], pool, set())
    assert found("Their canopy traps moisture.") == [walk]          # not the English canopy
    assert found("Logging destroys them.") == [own]                 # from its own article
    # nothing but the subject in common: the photo's own title must say it
    assert found("Tropical rainforests are old.") == [plain]
    assert found("Nobody knows why.") == []
    assert photos.label_of(own, sub, photos.specific("Logging destroys them.")) == \
        "Deforestation by logging"


def test_ai_pictures_and_greenhouses_are_not_photos(settings, monkeypatch):
    bad = [photo("Rainforest", "AI-generated tropical rainforest"),
           photo("Tropical rainforest greenhouse"), photo("Tropical rainforest, Midjourney")]
    good = photo("Tropical rainforest, Peru")
    monkeypatch.setattr(commons, "search", lambda *a, **k: [*bad, good])
    assert photos.subject_pool(settings, "tropical rainforests", []) == [good]


@needs_ffmpeg
def test_scenes_without_names_get_subject_photos(job, monkeypatch):
    pl, j = job
    monkeypatch.setattr(pl, "_subject", lambda job_id: "the tropical rainforests")
    monkeypatch.setattr(commons, "search", lambda q, *a, **k: [
        photo(f"Tropical rainforest {i}", "Peru") for i in range(4)])
    write_json(pl.paths(j).script, Script(title="Rainforests", hook="h", scenes=[
        Scene(id=f"s{i}", narration=t) for i, t in enumerate(
            ["Why do they matter?", "Rainforests are old.", "People like them.",
             "Nothing else is like it.", "Rainforests are wet.", "That is why."], 1)]).model_dump())
    pl.set_job_options(j, photos=True)
    pl.assets(j)
    assert [a.scene_id for a in pl.manifest(j).scenes if a.kind == "image"] == ["s2", "s5"]
    first = pl.manifest(j).scenes[1].sha256
    pl.photo_change(j, "s2", "photo")  # ↻ another
    assert pl.manifest(j).scenes[1].sha256 != first
