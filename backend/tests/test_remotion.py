"""Remotion renderer: plan maths (zoom limits, transitions, caption frames) and one real
render (skipped when the video/ project is not installed)."""

from __future__ import annotations

import pytest
from conftest import needs_ffmpeg

from faceless_studio import remotion
from faceless_studio.schemas import Caption, SceneAsset, Word
from faceless_studio.util import read_json


def test_colours_and_zoom_limits():
    assert remotion.ass_to_css("&H0000D7FF") == "#ffd700"
    assert remotion.ass_to_css("&H00FFFFFF") == "#ffffff"
    # big photo: close-ups may zoom deep; small photo: only a slight push
    assert remotion.max_zoom(4000, 3000, 1080, 1920, 1.3) == 1.5
    assert remotion.max_zoom(800, 600, 1080, 1920, 1.3) == 1.04
    # never enlarged more than max_upscale (cover scale x zoom)
    w, h = 2000, 2900
    z = remotion.max_zoom(w, h, 1080, 1920, 1.3)
    assert remotion.cover_scale(w, h, 1080, 1920) * z <= 1.3 + 1e-3


def test_motion_pans_landscape_and_zooms_portrait():
    land = remotion.motion(0, 0, "image", 4000, 3000, 1080, 1920, 1.3)
    assert land["x0"] != land["x1"] and land["z1"] - land["z0"] < 0.05  # pans across
    port = remotion.motion(0, 0, "image", 2000, 3600, 1080, 1920, 1.3)
    assert port["x0"] == port["x1"] and port["z1"] > port["z0"]  # zooms in
    close = remotion.motion(0, 1, "image", 4000, 3000, 1080, 1920, 1.3)
    assert close["z0"] > 1.3  # close-up


def test_caption_events_frames_and_highlight():
    caps = [Caption(index=1, start=1.0, end=2.0, text="IKEA's stores"),
            Caption(index=2, start=2.0, end=2.6, text="wind")]
    words = [Word(text="IKEA's", start=1.0, end=1.4), Word(text="stores", start=1.5, end=1.9),
             Word(text="wind", start=2.0, end=2.5)]
    ev = remotion.caption_events(caps, words, 30)
    assert ev[0]["from"] == 30 and ev[0]["to"] == 60
    assert [w["from"] for w in ev[0]["lines"][0]] == [30, 45]  # real word times
    flat = remotion.caption_events(caps, words, 30, highlight=False)
    assert [w["from"] for w in flat[0]["lines"][0]] == [30, 30]


def test_plan_transitions_and_shots(settings):
    a = [SceneAsset(scene_id=f"s{i}", kind="image", path="x", sha256="0", license="l",
                    commercial_use=True, provider="upload") for i in range(3)]
    from faceless_studio.render import shot_plan
    frames = [90, 200, 60]
    plan = remotion.build_plan(
        settings, [(x, f"media/{x.scene_id}.jpg", 3000, 4000, i) for i, x in enumerate(a)],
        frames, sum(frames), [], [shot_plan(x, n, 30, 4.0) for x, n in zip(a, frames, strict=True)],
        [0, 0, 0])
    sc = plan["scenes"]
    assert [x["from"] for x in sc] == [0, 90, 290]
    assert sc[0]["transition"] == "none" and sc[1]["transition"] != "none"
    assert len(sc[1]["shots"]) == 2 and sum(s["frames"] for s in sc[1]["shots"]) == 200
    assert plan["durationInFrames"] == 350 and plan["transitionFrames"] == 10


def test_watermark_in_plan_and_ffmpeg_command(settings, tmp_path):
    from faceless_studio.render import RenderPlan, final_cmd
    assert settings.watermark_file() is not None  # content/brand/5wknow-watermark.png
    a = SceneAsset(scene_id="s0", kind="image", path="x", sha256="0", license="l",
                   commercial_use=True, provider="upload")
    plan = remotion.build_plan(settings, [(a, "media/s0.jpg", 3000, 4000, 0)], [60], 60, [],
                               [[(60, None)]], [0], watermark="media/watermark.png")
    assert plan["watermark"]["src"] == "media/watermark.png"
    assert plan["watermark"]["corner"] == "top-left" and plan["watermark"]["top"] == 200
    rp = RenderPlan(540, 960, 30, 60, [60], 2.0, True, "libx264")
    cmd = " ".join(final_cmd(tmp_path / "c.txt", tmp_path / "a.wav", None, rp, settings,
                             tmp_path, tmp_path / "o.mp4"))
    assert "5wknow-watermark.png" in cmd and "overlay=20:100" in cmd  # scaled for the preview
    settings.render.watermark = ""  # turned off: plain command, no logo
    assert settings.watermark_file() is None
    cmd = final_cmd(tmp_path / "c.txt", tmp_path / "a.wav", None, rp, settings, tmp_path,
                    tmp_path / "o.mp4")
    assert "-vf" in cmd and "-filter_complex" not in cmd


@needs_ffmpeg
@pytest.mark.skipif(not remotion.available(
    __import__("faceless_studio.config").config.get_settings())[0],
    reason="Remotion not installed (cd video && npm ci)")
def test_real_remotion_render(pipeline, short_script, research_file, small_limits, tone_tts):
    pl = small_limits(pipeline)
    pl.s.render.engine = "remotion"
    j = pl.studio.create_job("Remotion render test").id
    pl.draft(j, script_file=short_script, research_file=research_file)
    pl.approve_script(j, "t")
    pl.voice(j, tts=tone_tts)
    pl.assets(j)
    pl.subtitles(j, approximate=True)
    o = pl.render(j, preview=True)
    d = o.details
    assert d["engine"] == "remotion" and d["validation_ok"] and not d["fallbacks"]
    assert read_json(pl.paths(j).render_dir / "validation.preview.json")["ok"]
