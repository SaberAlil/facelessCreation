"""QA scans on deliberately broken sample videos (V2 §23, §36): black frames, a frozen
picture, long silence — and a clean moving sample that must pass."""

from __future__ import annotations

from conftest import needs_ffmpeg

from faceless_studio import qa
from faceless_studio.util import run


def _make(path, vf: str, af: str, seconds: float) -> None:
    run(["ffmpeg", "-hide_banner", "-y", "-nostdin", "-f", "lavfi", "-i", vf, "-f", "lavfi",
         "-i", af, "-t", str(seconds), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(path)], timeout=120)


@needs_ffmpeg
def test_broken_samples_are_caught(tmp_path):
    black = tmp_path / "black.mp4"
    _make(black, "color=c=black:s=320x240:r=30", "anullsrc=r=48000:cl=stereo", 3)
    assert qa.black_segments(black) and qa.silent_segments(black)
    frozen = tmp_path / "frozen.mp4"
    _make(frozen, "color=c=0x4929DC:s=320x240:r=30", "sine=f=440:r=48000", 10)
    assert qa.frozen_segments(frozen) and not qa.black_segments(frozen)
    assert not qa.silent_segments(frozen)
    moving = tmp_path / "moving.mp4"
    _make(moving, "testsrc2=s=320x240:r=30", "sine=f=330:r=48000", 10)
    assert not qa.black_segments(moving) and not qa.frozen_segments(moving)
    assert not qa.silent_segments(moving)


def test_chapter_rules():
    assert qa.chapter_problems(["0:00 Intro", "1:10 Middle", "3:00 End"]) == []
    assert "first chapter must start at 0:00" in qa.chapter_problems(
        ["0:05 Intro", "1:10 Middle", "3:00 End"])
    assert "fewer than 3 chapters" in qa.chapter_problems(["0:00 Intro", "1:10 End"])
    assert any("10 s" in p for p in qa.chapter_problems(["0:00 A", "0:05 B", "1:00 C"]))


def test_not_run_is_never_a_pass():
    m = qa.Manifest()
    m.add("visual", "no black frames", "hard", None, "no render")
    m.add("audio", "aligned captions", "review", True)
    r = m.result()
    assert r["overall"] == "needs_review" and r["checks"][0]["status"] == "not_run"
    m.add("technical", "codec", "hard", False, "vp9")
    assert m.result()["overall"] == "blocked"
