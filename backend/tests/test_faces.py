"""No recognisable people in the foreground (face check, Commons personality rights)."""

from __future__ import annotations

import pytest
from conftest import REPO, needs_ffmpeg

from faceless_studio import assets as assets_mod
from faceless_studio import faces
from faceless_studio.providers import commons
from faceless_studio.util import run

MODEL = REPO / "models" / "face" / faces.MODEL_NAME


def test_face_size_on_screen(monkeypatch, tmp_path):
    # 4000x3000 photo: covers 1080x1920 at 0.64x, close-up zoom 1.35
    monkeypatch.setattr(faces, "detect", lambda p, m: (4000, 3000, [(400.0, 0.9)]))
    assert faces.largest_face_on_screen(tmp_path / "x.jpg", tmp_path) == 346
    monkeypatch.setattr(faces, "detect", lambda p, m: (4000, 3000, [(60.0, 0.9)]))
    assert faces.largest_face_on_screen(tmp_path / "x.jpg", tmp_path) == 52  # crowd: fine
    monkeypatch.setattr(faces, "detect", lambda p, m: (4000, 3000, []))
    assert faces.largest_face_on_screen(tmp_path / "x.jpg", tmp_path) == 0


def test_commons_personality_rights_skipped():
    al = ["cc0"]
    page = {"title": "File:Shopper.jpg", "imageinfo": [{
        "mime": "image/jpeg", "width": 4000, "height": 3000, "url": "https://upload.wikimedia.org/a",
        "extmetadata": {"LicenseShortName": {"value": "CC0"},
                        "Restrictions": {"value": "personality"}}}]}
    assert commons._parse(page, al, 1200) is None
    page["imageinfo"][0]["extmetadata"]["Restrictions"] = {"value": ""}
    assert commons._parse(page, al, 1200) is not None


@needs_ffmpeg
def test_person_photos_skipped_in_automatic_picks(settings, tmp_path, monkeypatch):
    img = tmp_path / "p.jpg"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=2000x3000",
         "-frames:v", "1", str(img)], timeout=30)
    settings.paths.data_dir = tmp_path / "data"
    monkeypatch.setattr(faces, "largest_face_on_screen", lambda *a, **k: 300)
    monkeypatch.setattr(faces, "largest_person_on_screen", lambda *a, **k: 0.0)
    assert assets_mod.person_in_foreground(settings, img) == "face 300 px tall"
    assert not assets_mod._download_sharp(settings, tmp_path / "dl.jpg",
                                          lambda d: d.write_bytes(img.read_bytes()))
    settings.visuals.max_face_px = 0  # face check off, person check on (nobody found)
    assert assets_mod.person_in_foreground(settings, img) == ""


@needs_ffmpeg
def test_person_seen_from_behind_skipped(settings, tmp_path, monkeypatch):
    img = tmp_path / "q.jpg"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=2000x3000",
         "-frames:v", "1", str(img)], timeout=30)
    settings.paths.data_dir = tmp_path / "data"
    monkeypatch.setattr(faces, "largest_face_on_screen", lambda *a, **k: 0)  # no face seen
    monkeypatch.setattr(faces, "largest_person_on_screen", lambda *a, **k: 0.72)
    assert "72%" in assets_mod.person_in_foreground(settings, img)
    settings.visuals.max_person_frac = 0.8  # a figure in the middle distance passes
    assert assets_mod.person_in_foreground(settings, img) == ""


def test_person_share_of_screen(monkeypatch, tmp_path):
    # 4000x3000 landscape photo, person 1500 px tall: 0.64 x 1.35 x 1500 / 1920 = 0.675
    monkeypatch.setattr(faces, "detect_people", lambda p, m: (4000, 3000, [(1500.0, 0.8)]))
    assert faces.largest_person_on_screen(tmp_path / "x.jpg", tmp_path) == 0.675
    monkeypatch.setattr(faces, "detect_people", lambda p, m: (4000, 3000, []))
    assert faces.largest_person_on_screen(tmp_path / "x.jpg", tmp_path) == 0.0


@needs_ffmpeg
@pytest.mark.skipif(not MODEL.is_file(), reason="face model not downloaded")
def test_real_detector_runs(tmp_path):
    img = tmp_path / "pattern.png"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1600x1200",
         "-frames:v", "1", str(img)], timeout=30)
    w, h, found = faces.detect(img, REPO / "models")
    assert (w, h) == (1600, 1200) and found == []  # a test pattern has no faces
    if (REPO / "models" / "person" / faces.PERSON_MODEL).is_file():
        assert faces.detect_people(img, REPO / "models")[2] == []  # ...and no people
