"""Horizontal long videos (16:9, 6-10 min): settings, landscape stock footage, the long
script prompt with its chunked storyboard, and one job made end to end (test tone, short
limits, FFmpeg renderer)."""

from __future__ import annotations

import httpx
import pytest
from conftest import needs_ffmpeg
from test_scripts_llm import FakeOllama, _research

from faceless_studio import providers
from faceless_studio.config import LLMConfig, LongConfig, ResourceConfig
from faceless_studio.media import media_dims
from faceless_studio.providers.llm import OllamaScriptProvider
from faceless_studio.providers.stock import PexelsProvider
from faceless_studio.schemas import JobState, RightsStatus


def test_long_settings_are_a_copy(settings):
    long = settings.for_shape("long")
    assert (long.render.width, long.render.height) == (1920, 1080)
    assert long.duration_gate() is long.fivew.long and long.duration_gate().ok(600)
    assert long.script.target_words_min == 900 and long.stock.orientation == "landscape"
    assert long.render.watermark_corner == "top-right"
    # the Shorts settings are untouched
    assert (settings.render.width, settings.render.height) == (1080, 1920)
    assert settings.stock.orientation == "portrait"
    assert settings.for_shape("short") is settings


def test_pexels_picks_landscape_full_hd():
    v = {"id": 1, "url": "u", "duration": 9, "image": "", "user": {"name": "A"},
         "video_files": [{"file_type": "video/mp4", "width": w, "height": h, "link": f"{w}x{h}"}
                         for w, h in [(1080, 1920), (1280, 720), (1920, 1080), (3840, 2160)]]}
    assert PexelsProvider._candidate(v, landscape=True)["link"] == "1920x1080"
    assert PexelsProvider._candidate(v)["link"] == "1080x1920"


def _scenes(n: int) -> list[dict]:
    return [{"narration": f"p{i}", "visual_concept": f"shot {i}",
             "stock_search_terms": [f"term {i}"], "overlay": "", "claim_ids": ["c1"]}
            for i in range(n)]


def _storyboard(n: int) -> dict:
    return {"title": "Long title", "hook": "Hook.", "narration": "x", "scenes": _scenes(n),
            "claims": [{"claim_id": "c1", "text": "a claim", "supporting_source_ids": ["S1"],
                        "needs_review": False}],
            "youtube_title": "Y", "youtube_description": "d", "tiktok_caption": "t",
            "instagram_caption": "i", "hashtags": ["#a"]}


def test_long_script_prompt_and_chunked_storyboard(tmp_path, monkeypatch):
    monkeypatch.setattr(providers.llm, "query_gpu", lambda: None)
    monkeypatch.setattr(providers.llm, "MAX_POLISH", 0)  # the same paragraph 20 times
    # 20 different paragraphs of ~25 words (one beat each with the long beat size), written in
    # six sections; the outline answer is unusable, so the default sections are used
    def para(i):
        return " ".join(f"w{chr(97 + i)}{chr(97 + k)}" for k in range(25)).capitalize() + "."
    parts = [range(0, 4), range(4, 8), range(8, 11), range(11, 14), range(14, 17), range(17, 20)]
    prose = ["\n\n".join(para(i) for i in p) for p in parts]
    # storyboard in parts of 10 paragraphs. Part 1: 4 scenes, asked again, then all 10.
    # Part 2 stays short (3, 2, 1 scenes): the best answer is kept and blank scenes keep
    # every visual matched to its paragraph.
    fake = FakeOllama(["no outline", *prose, _storyboard(4), _storyboard(10), _storyboard(3),
                       _storyboard(2),
                       _storyboard(1)])
    prov = OllamaScriptProvider(LLMConfig(host="http://ollama.test"), ResourceConfig(),
                                tmp_path / "locks", transport=httpx.MockTransport(fake))
    sc = prov.generate("topic", _research(), "Chan", 400, 600, long_form=LongConfig())
    system = fake.chats[1]["messages"][0]["content"]
    assert "section 1 of 6" in fake.chats[1]["messages"][1]["content"]
    assert "Already said" in fake.chats[2]["messages"][1]["content"]
    assert "6-10 minute YouTube video" in system and "10 to 14 short" in system
    assert len(fake.chats) == 12
    assert "return exactly 10 scenes" in fake.chats[8]["messages"][-1]["content"]
    assert len(sc.scenes) == 20 and sc.scenes[0].narration == para(0)
    assert sc.scenes[9].visual == "shot 9"
    assert sc.scenes[12].visual == "shot 2" and sc.scenes[13].visual == ""
    assert [c.id for c in sc.claims] == ["c1", "p2-c1"]
    assert sc.scenes[0].claim_ids == ["c1"] and sc.scenes[10].claim_ids == ["p2-c1"]


@needs_ffmpeg
def test_long_video_end_to_end(pipeline, short_script, research_file, small_limits, tone_tts,
                               monkeypatch):
    pl = small_limits(pipeline)
    L = pl.s.long
    L.hard_words_min, L.min_estimated_s = 5, 1
    j = pl.studio.create_job("Long video test").id
    pl.make_long(j)
    assert pl.shape(j) == "long" and pl.job_options(j)["shape"] == "long"
    pl.draft(j, script_file=short_script, research_file=research_file)
    with pytest.raises(Exception, match="already has a script"):
        pl.make_long(j)
    pl.approve_script(j, "t")
    pl.voice(j, tts=tone_tts)
    pl.assets(j)
    pl.set_rights(j, None, RightsStatus.CONFIRMED)
    pl.approve_assets(j, "t")
    pl.subtitles(j, approximate=True)
    o = pl.render(j)
    assert o.details["validation_ok"], o.details
    assert media_dims(pl.paths(j).final)[:2] == (1920, 1080)
    assert pl.stage_fresh(j, "render")  # freshness uses the long settings too
    monkeypatch.setattr(pl, "final_checklist", lambda job_id: [])  # tone audio is demo audio
    pl.approve_final(j, "t")
    pl.export(j)
    assert pl.refresh(j) == JobState.EXPORTED
    names = {f.name for f in pl.paths(j).export_dir.iterdir()}
    assert f"{j}-thumbnail.jpg" in names and "youtube.txt" in names
    assert "tiktok.txt" not in names and "instagram.txt" not in names
    # generated thumbnails (3840x2160) with Remotion; else one from the cover (1280x720)
    assert media_dims(pl.paths(j).export_dir / f"{j}-thumbnail.jpg")[:2] in (
        (3840, 2160), (1280, 720))
    # outside the job the pipeline is back on the Shorts settings
    assert (pl.s.render.width, pl.s.render.height) == (1080, 1920)
