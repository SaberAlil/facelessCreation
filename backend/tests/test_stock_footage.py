"""Pexels stock footage per scene (fake Pexels, FFmpeg test clips), your own search, .env."""

from __future__ import annotations

import os
import shutil

import pytest
from conftest import needs_ffmpeg

from faceless_studio import assets as assets_mod
from faceless_studio.config import load_dotenv
from faceless_studio.schemas import Scene
from faceless_studio.util import run


@pytest.fixture
def media_files(tmp_path):
    """TEST FIXTURE: FFmpeg test patterns standing in for downloaded stock files."""
    clip, still, thumb = tmp_path / "clip.mp4", tmp_path / "still.jpg", tmp_path / "t.jpg"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         "testsrc2=size=1080x1920:rate=30:duration=2", "-pix_fmt", "yuv420p", str(clip)],
        timeout=60)
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=2000x3000",
         "-frames:v", "1", str(still)], timeout=30)
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=360x640",
         "-frames:v", "1", str(thumb)], timeout=30)
    return {"clip": clip, "still": still, "thumb": thumb}


class FakePexels:
    """TEST FIXTURE: answers like the Pexels API, serving local test files."""

    def __init__(self, files, clips, photos=()):
        self.files, self.clips, self.photos = files, list(clips), list(photos)
        self.calls: list[tuple[str, str]] = []

    def search(self, term, per_page=40):
        self.calls.append(("video", term))
        return [dict(c) for c in self.clips]

    def search_photos(self, term, per_page=15):
        self.calls.append(("photo", term))
        return [dict(p) for p in self.photos]

    def download(self, cand, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = self.files["thumb"] if "thumb" in cand["link"] else \
            self.files["clip"] if cand["link"].endswith(".mp4") else self.files["still"]
        shutil.copyfile(src, dest)
        return dest


def _clip(i, duration=8):
    return {"id": i, "page_url": f"https://www.pexels.com/video/{i}/", "creator": "Ana",
            "duration": duration, "width": 1080, "height": 1920, "kind": "video",
            "link": f"https://videos.pexels.com/{i}.mp4",
            "thumb": f"https://images.pexels.com/thumb-{i}.jpg"}


def _photo(i):
    return {"id": i, "page_url": f"https://www.pexels.com/photo/{i}/", "creator": "Bo",
            "width": 2000, "height": 3000, "kind": "image", "description": "a receipt",
            "link": f"https://images.pexels.com/{i}.jpeg", "thumb": ""}


def _sources(pipeline, j, fake, seconds=4.0):
    pipeline.s.stock.pexels_enabled = True  # the fake stands in for the real API
    src = assets_mod._Sources(pipeline.s, pipeline.studio.db, pipeline.paths(j),
                              ["library", "commons", "pexels"])
    src._pexels, src._pexels_checked = fake, True
    src.seconds = {"s01": seconds}
    return src


def test_named_scenes_keep_their_sources_first():
    named = Scene(id="s01", narration="x", search_terms=["IKEA store interior"])
    event = Scene(id="s01", narration="x", search_terms=["Black Friday crowd"])
    generic = Scene(id="s01", narration="x", search_terms=["Shopping cart", "checkout"])
    assert assets_mod._named_scene(named, "Why IKEA uses winding paths")
    assert assets_mod._named_scene(event, "5 facts about shopping")
    assert not assets_mod._named_scene(generic, "Why IKEA uses winding paths")


@needs_ffmpeg
def test_generic_scene_gets_a_long_enough_clip_first(pipeline, media_files, monkeypatch):
    from faceless_studio.providers import commons
    commons_calls = []
    monkeypatch.setattr(commons, "search", lambda *a, **k: commons_calls.append(a[0]) or [])
    j = pipeline.studio.create_job("Why receipts fade").id
    fake = FakePexels(media_files, [_clip(1, duration=3), _clip(2, duration=9)])
    sc = Scene(id="s01", narration="Receipts fade.", search_terms=["receipt printer"])
    a = assets_mod.pick_for_scene(_sources(pipeline, j, fake), sc, 0, None, "Why receipts fade",
                                  set(), set())
    assert a.kind == "video" and a.provider == "pexels" and a.reason == "Pexels stock video"
    assert a.candidates[-1] == "pexels:video:2"  # clip 1 is shorter than the scene (+1 s)
    assert fake.calls[0] == ("video", "receipt printer") and commons_calls == []
    assert "Ana on Pexels" in a.attribution


@needs_ffmpeg
def test_clip_with_a_person_skipped_then_photo_fallback(pipeline, media_files, monkeypatch):
    from faceless_studio.providers import commons
    monkeypatch.setattr(commons, "search", lambda *a, **k: [])  # never the real Commons
    j = pipeline.studio.create_job("Why receipts fade").id
    real = assets_mod.person_in_foreground
    monkeypatch.setattr(assets_mod, "person_in_foreground",
                        lambda s, p: "face 300 px tall" if "thumb-video-5" in p.name
                        else real(s, p))
    fake = FakePexels(media_files, [_clip(5)], [_photo(7)])
    sc = Scene(id="s01", narration="Receipts fade.", search_terms=["receipt"])
    a = assets_mod.pick_for_scene(_sources(pipeline, j, fake), sc, 0, None, "t", set(), set())
    assert a.kind == "image" and a.reason == "Pexels stock photo"
    assert ("photo", "receipt") in fake.calls


@needs_ffmpeg
def test_search_with_your_own_words(pipeline, short_script, research_file, small_limits,
                                    tone_tts, media_files, monkeypatch):
    pl = small_limits(pipeline)
    j = pl.studio.create_job("Search test").id
    pl.draft(j, script_file=short_script, research_file=research_file)
    pl.approve_script(j, "t")
    pl.voice(j, tts=tone_tts)
    pl.assets(j)
    fake = FakePexels(media_files, [_clip(9)])
    monkeypatch.setattr(assets_mod._Sources, "pexels", lambda self: fake)
    from faceless_studio.providers import commons, openverse
    monkeypatch.setattr(commons, "search", lambda *a, **k: [])
    monkeypatch.setattr(openverse, "search", lambda *a, **k: [])
    pl.scene_picture(j, "s02", "search", query="  receipt   printer ")
    a = next(x for x in pl.manifest(j).scenes if x.scene_id == "s02")
    assert ("video", "receipt printer") in fake.calls
    assert a.provider == "pexels" and "search 'receipt printer'" in a.reason
    assert a.reason.startswith("manual")  # kept when the pictures are re-picked


def test_dotenv_fills_only_missing_variables(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comment\nFACELESS_TEST_A=from-file\nexport FACELESS_TEST_B='quoted'\n"
                   "FACELESS_TEST_C=from-file\n", encoding="utf-8")
    monkeypatch.delenv("FACELESS_TEST_A", raising=False)
    monkeypatch.delenv("FACELESS_TEST_B", raising=False)
    monkeypatch.setenv("FACELESS_TEST_C", "already-set")
    load_dotenv(env)
    assert os.environ["FACELESS_TEST_A"] == "from-file"
    assert os.environ["FACELESS_TEST_B"] == "quoted"
    assert os.environ["FACELESS_TEST_C"] == "already-set"
    for k in ("FACELESS_TEST_A", "FACELESS_TEST_B"):
        monkeypatch.delenv(k, raising=False)
