"""One click per video: series style (voice, colour), closing line, sounds, titles, script and
photo rules, the automatic run and the owner's confirmation."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import needs_ffmpeg

from faceless_studio import compliance, one_click, photos, script_quality, sfx, titles, voice
from faceless_studio.evidence import names_subject
from faceless_studio.providers.tts import VOICES
from faceless_studio.render import audio_mix_cmd
from faceless_studio.schemas import JobState, Scene, Script, ScriptClaim
from faceless_studio.util import FacelessError, GateError, read_json, run, write_json

W = ("WHO", "WHAT", "WHERE", "WHEN", "WHY")


def script(*narration: str, claims=()) -> Script:
    return Script(title="Test title", hook="Test hook.", provider="ollama:qwen3:4b",
                  claims=list(claims),
                  scenes=[Scene(id=f"s{i}", narration=t) for i, t in enumerate(narration, 1)])


def new_job(pl, w="WHEN", **opts):
    j = pl.studio.create_job(f"{w} did it start?", calendar_ref={"extra": {"W": w}}).id
    write_json(pl.paths(j).root / "options.json", {"visuals": "animated", "format": "why",
                                                   "look": "clean", **opts})
    return j


# ---------------------------------------------------------------- series style
def test_each_series_has_its_own_voice_and_colour(settings):
    fw = settings.fivew
    assert set(fw.voices) == set(W) and len(set(fw.voices.values())) == 5
    assert set(fw.voices.values()) <= set(VOICES)
    assert len(set(compliance.W_COLORS.values())) == 5
    # the Remotion project draws with the same colours
    src = (Path(__file__).parents[2] / "video/src/scenes.tsx").read_text()
    block = src[src.index("export const ACCENT"):][:400]
    assert dict(re.findall(r"(WH\w+|WHY): '(#\w+)'", block)) == compliance.W_COLORS


def test_new_style_is_stored_and_old_videos_keep_theirs(pipeline):
    pl = pipeline
    a = new_job(pl, "WHERE")
    assert pl.adopt_style(a)
    o = pl.job_options(a)
    assert (o["voice"], o["photos"], o["sfx"]) == ("bf_emma", True, True)
    assert o["follow"] == pl.s.fivew.follow_line
    assert pl.look(a)["accent"] == compliance.W_COLORS["WHERE"]
    assert {"circle", "rise"} <= set(pl.look(a)["transitions"])
    assert not pl.adopt_style(a)  # once
    # chosen by the owner: kept
    b = new_job(pl, "WHERE", voice="am_puck", photos=False)
    pl.adopt_style(b)
    assert pl.job_options(b)["voice"] == "am_puck" and pl.job_options(b)["photos"] is False
    # a confirmed video keeps its style (and its hashes) unless the owner asks
    c = new_job(pl, "WHO")
    before = (pl.look(c), pl._tts_settings(c))
    pl.studio.approve(c, "final", "h", "owner", "", {})
    assert not pl.adopt_style(c) and (pl.look(c), pl._tts_settings(c)) == before
    assert pl.adopt_style(c, force=True)


def test_a_short_leaves_room_for_the_closing_line(pipeline):
    j = new_job(pipeline, "WHY")
    base = pipeline.settings_for(j).script.target_words_max
    pipeline.adopt_style(j)
    assert pipeline.settings_for(j).script.target_words_max == base - 10
    assert pipeline.s.script.target_words_max == base  # only this job


@needs_ffmpeg
def test_closing_line_is_spoken_after_the_last_scene(pipeline, tone_tts, small_limits):
    pl = small_limits(pipeline)
    j = new_job(pl, "WHY")
    sc = script("One two three four.", "Five six seven eight nine.")
    plain, _ = voice.synthesize_narration(pl.s, pl.paths(j), sc, tone_tts)
    vt, _ = voice.synthesize_narration(pl.s, pl.paths(j), sc, tone_tts, outro="Follow us today.")
    assert plain.outro_start is None and len(vt.scenes) == 2
    assert vt.scenes[-1].speech_end < vt.outro_start < vt.duration
    assert vt.scenes[-1].end == pytest.approx(vt.duration, abs=0.01)
    assert vt.duration > plain.duration + 0.8
    pl.adopt_style(j)
    assert pl._spoken_follow(j).startswith("Follow Five W Know")  # how it is said


# -------------------------------------------------------------------- sounds
def test_sounds_are_few_and_apart():
    types = ["QuestionReveal", "BigNumber", "", "ObjectRow", "FactCard", "Counter"] * 8
    starts = [i * 2.2 for i in range(len(types))]
    for shape in ("short", "long"):
        ev = sfx.plan(types, starts, 110, shape, outro_start=104)
        assert len(ev) <= sfx.MAX[shape]
        inner = [t for t, _ in ev[:-1]]
        assert all(b - a >= sfx.GAP[shape] for a, b in zip(inner, inner[1:], strict=False))
        assert ev[-1] == (104, "ding") and all(t < 104 for t, _ in ev[:-1])
    assert sfx.plan(["FactCard"], [0.0], 5) == [(0.05, "hit")]


def test_sound_track_and_mix(tmp_path, settings):
    f = sfx.write_track([(0.1, "hit"), (1.0, "whoosh"), (2.0, "pop"), (2.5, "ding")], 4,
                        tmp_path / "x.wav")
    import wave
    with wave.open(str(f)) as w:
        assert abs(w.getnframes() / w.getframerate() - 4) < 0.01
    cmd = audio_mix_cmd(Path("n.wav"), None, 4, settings, tmp_path / "o.wav", f)
    assert str(f) in cmd and "[1:a]" in cmd[cmd.index("-filter_complex") + 1]
    both = audio_mix_cmd(Path("n.wav"), Path("m.mp3"), 4, settings, tmp_path / "o.wav", f)
    assert "[2:a]" in both[both.index("-filter_complex") + 1]
    assert audio_mix_cmd(Path("n.wav"), None, 4, settings, Path("o.wav")) == \
        audio_mix_cmd(Path("n.wav"), None, 4, settings, Path("o.wav"), None)


@needs_ffmpeg
def test_mix_with_sounds_runs(tmp_path, settings):
    n = tmp_path / "n.wav"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=2:r=24000", str(n)],
        timeout=30)
    f = sfx.write_track([(0.5, "pop")], 2, tmp_path / "x.wav")
    out = tmp_path / "o.wav"
    run(audio_mix_cmd(n, None, 2, settings, out, f), timeout=60)
    assert out.stat().st_size > 100_000


# -------------------------------------------------------------------- titles
def test_titles_stay_true_and_prefer_curiosity():
    sc = script("Stores sell some items at a loss on Black Friday.",
                "That is not a mistake: 3 of 10 shoppers buy more.")
    q = "Why do stores sell some items at a loss?"
    assert titles.truth_problems("Why Stores Lose Money on Purpose", sc, q) == []
    assert titles.truth_problems("7 Tricks Stores Use", sc, q)          # a figure of its own
    assert titles.truth_problems("How Walmart and Amazon Trick You", sc, q)  # names of its own
    plain = script("Coral reefs hold a quarter of marine life.")
    assert titles.truth_problems("Coral Reefs Are Not Alive", plain, "What are coral reefs?")
    good = titles.score("Why Stores Lose Money on Purpose", q, "T", "stores")
    assert good > titles.score("Stores Explained", q, "T", "stores")
    assert good > titles.score(q, q, "T", "stores")


def test_titles_are_ranked_and_the_owner_decides(tmp_path, settings, monkeypatch):
    sc = script("Stores lose money on some items on Black Friday.", "They do it on purpose.")
    q = "Why do stores sell some items at a loss?"
    monkeypatch.setattr(titles, "llm_titles", lambda *a: [
        "SHOCKING Store Secrets", "Stores Explained", "Why Stores Lose Money on Purpose"])
    r = titles.generate(settings, tmp_path, sc, q, "stores", script_hash="1")
    assert r["selected"] == "Why Stores Lose Money on Purpose"
    assert [c for c in r["candidates"] if "SHOCKING" in c["title"]][0]["problems"]
    titles.choose(tmp_path, "My own title about stores")
    r = titles.generate(settings, tmp_path, sc, q, "stores", script_hash="2")
    assert r["selected"] == "My own title about stores" and r["chosen_by"] == "owner"
    with pytest.raises(FacelessError):
        titles.choose(tmp_path, "<b>")


# ------------------------------------------------------------ script and posts
def test_weak_openings_and_endings_are_found():
    body = "It costs money. People pay for it. Cities grow fast. Roads fill up."
    assert any("cliché" in w for w in script_quality.weak_points(f"Did you know this? {body}"))
    assert any("definition" in w for w in script_quality.weak_points(
        f"A public good is a thing that everyone shares. {body}"))
    assert any("ending" in w for w in script_quality.weak_points(
        f"Half the lights went out. {body} In conclusion, lights matter."))
    assert script_quality.weak_points(f"Half the city went dark in a minute. {body}") == []


def test_post_texts_lose_invented_figures():
    said = "Rainforests hold 40 percent of species."
    assert script_quality.clean_post("They hold 4:00% of life! Amazing.", said) == "Amazing."
    assert script_quality.clean_post("They hold 40:00% of species.", said) == \
        "They hold 40% of species."
    assert script_quality.clean_post("No figures here. #facts2026", said) == \
        "No figures here. #facts2026"


# -------------------------------------------------------------------- photos
def test_dark_blurred_and_repeated_photos_are_refused(tmp_path):
    import cv2
    import numpy as np
    rng = np.random.default_rng(1)

    def save(name, img):
        f = tmp_path / name
        cv2.imwrite(str(f), np.clip(img, 0, 255).astype("uint8"))
        return f
    noise = rng.normal(0, 1, (480, 640))
    assert photos.weak_picture(save("dark.png", 40 + noise * 25)) == "too dark"
    assert photos.weak_picture(save("space.png", np.full((480, 640), 20.0))) == ""
    assert photos.weak_picture(save("flat.png", np.full((480, 640), 128.0))) == "blurred"
    page = np.full((480, 640), 250.0)
    page[200:240, 60:500] = noise[200:240, 60:500] * 60 + 90
    assert "chart" in photos.weak_picture(save("chart.png", page))
    big = cv2.resize(rng.uniform(60, 220, (12, 16)), (640, 480), interpolation=cv2.INTER_CUBIC)
    other = cv2.resize(rng.uniform(60, 220, (12, 16)), (640, 480), interpolation=cv2.INTER_CUBIC)
    seen: list = []
    assert photos.weak_picture(save("a.png", big + noise * 9), seen) == ""
    assert "almost the same" in photos.weak_picture(save("b.png", big * 0.9 + noise * 12), seen)
    assert photos.weak_picture(save("c.png", other + noise * 9), seen) == ""


def test_half_of_a_hyphenated_number_is_not_a_figure():
    from faceless_studio.scene_plan import _number_in
    assert _number_in("a 130-year-old cylinder") is None
    assert _number_in("40–75 percent of species") is None
    assert _number_in("It holds 164 kilograms.")[0] == "164"


def test_a_page_that_never_names_its_subject_is_no_source():
    assert not names_subject("Tropical rainforest", "NASA Europa Clipper mission news")
    assert names_subject("Tropical rainforest", "Why tropical soils are poor")


# ------------------------------------------------------------------ one click
@pytest.fixture
def auto(pipeline, small_limits, tone_tts, monkeypatch):
    """A topic job whose script is written; narration and captions are test doubles."""
    pl = small_limits(pipeline)
    pl.s.studio.one_click = True
    pl.s.script.hard_words_min = 5
    real_voice, real_subs = type(pl).voice, type(pl).subtitles
    monkeypatch.setattr(pl, "voice", lambda j, **k: real_voice(pl, j, tts=tone_tts))
    monkeypatch.setattr(pl, "subtitles", lambda j, **k: real_subs(pl, j, approximate=True))
    monkeypatch.setattr(pl, "thumbnails", lambda j, **k: {})
    monkeypatch.setattr(titles, "llm_titles", lambda *a: [])
    monkeypatch.setattr(one_click, "_finish", lambda *a: None)
    j = new_job(pl, "WHEN")
    write_json(pl.paths(j).root / "options.json", {"visuals": "photos", "look": "clean"})
    write_json(pl.paths(j).research, {"topic": "t", "sources": [
        {"id": "S1", "url": "https://example.org/a", "title": "A", "accessed": "2026-11-26"}]})
    sc = script("First scene says a few words here.", "Second scene says more words.",
                "Third scene ends the test.", claims=[ScriptClaim(id="C1", text="A fact.",
                                                                  source_ids=["S1"])])
    write_json(pl.paths(j).script, sc.model_dump(mode="json"))
    return pl, j


@needs_ffmpeg
def test_everything_runs_until_the_owner_confirms(auto):
    pl, j = auto
    gate = pl.auto(j)
    assert gate.state == JobState.RENDERED and pl.paths(j).final.is_file()
    by = {k: pl.studio.latest_approval(j, k)["reviewer"] for k in ("script", "assets")}
    assert by == {"script": "auto", "assets": "auto"}  # never in the owner's name
    assert pl.studio.latest_approval(j, "final") is None
    v = pl.confirm_view(j)
    assert v["claims"][0]["text"] == "A fact." and v["doubtful"] == 1
    # the test narration is a tone: a demo voice can never be confirmed
    assert not v["ready"] and any("demo" in i["check"] for i in v["blocking"])
    with pytest.raises(GateError, match="not ready"):
        pl.confirm(j, "claude-test")
    # a changed script is made again by itself, and an edited one is never overwritten
    sc = pl.script(j)
    sc.scenes[0].narration = "First scene says other words now."
    sc.provider += "+edited"
    write_json(pl.paths(j).script, sc.model_dump(mode="json"))
    assert pl.auto(j).state == JobState.RENDERED
    assert pl.script(j).scenes[0].narration == "First scene says other words now."


@needs_ffmpeg
def test_confirm_accepts_listed_facts_and_captions(auto, monkeypatch):
    pl, j = auto
    pl.auto(j)
    vt = read_json(pl.paths(j).timing)
    real = type(pl).final_checklist

    def checklist(job_id):
        items = real(pl, job_id)
        for i in items:
            if "demo" in i["check"] or "length" in i["check"] or "duration" in i["check"]:
                i["ok"] = True
        return items
    monkeypatch.setattr(pl, "final_checklist", checklist)
    v = pl.confirm_view(j)
    assert v["ready"] and any(one_click.CAPTIONS in w for w in v["warnings"])
    pl.confirm(j, "claude-test")
    a = pl.studio.latest_approval(j, "final")
    assert a["reviewer"] == "claude-test"
    assert [i for i in a["checklist"]["checklist"] if i.get("accepted")][0]["check"] == \
        one_click.CAPTIONS
    assert pl.approval_valid(j, "final") and vt


def test_contradicted_facts_block_the_button(auto, monkeypatch):
    pl, j = auto
    monkeypatch.setattr(pl, "topic_id", lambda job_id: "t1")
    write_json(pl.paths(j).root / "evidence.json", {
        "inputs_hash": pl.evidence_input_hash(j), "status": "insufficient", "problems": [],
        "claims": [{"claim_id": "C1", "status": "conflicting"}]})
    sc = pl.script(j)
    sc.provider = "manual"  # a person's script: not rewritten, the owner must look
    write_json(pl.paths(j).script, sc.model_dump(mode="json"))
    rep = read_json(pl.paths(j).root / "evidence.json")
    rep["inputs_hash"] = pl.evidence_input_hash(j)
    write_json(pl.paths(j).root / "evidence.json", rep)
    with pytest.raises(GateError, match="contradicts"):
        pl.auto(j)
    v = pl.confirm_view(j)
    assert not v["ready"] and v["claims"][0]["status"] == "conflicting"
    assert any("contradicts" in i["check"] for i in v["blocking"])


def test_a_weak_model_script_is_rewritten_twice_then_shown(auto, monkeypatch):
    pl, j = auto
    n = {"draft": 0}
    monkeypatch.setattr(pl, "draft", lambda *a, **k: n.update(draft=n["draft"] + 1))
    pl.s.script.min_estimated_s = 500  # always too short
    with pytest.raises(GateError, match="needs you"):
        pl.auto(j)
    assert n["draft"] == one_click.MAX_REWRITES


def test_steps_still_wait_when_one_click_is_off(auto):
    pl, j = auto
    pl.s.studio.one_click = False
    assert pl.run_on(j).state == JobState.RESEARCH_REVIEW
    assert pl.studio.latest_approval(j, "script") is None


def test_confirm_api(settings):
    from fastapi.testclient import TestClient

    from faceless_studio.api import create_app
    app = create_app(settings)
    pl = app.state.pipeline
    c, H = TestClient(app), {"X-Faceless": "1"}
    j = new_job(pl, "WHEN")
    write_json(pl.paths(j).script, script("A b c.", "D e f.").model_dump(mode="json"))
    v = c.get(f"/api/jobs/{j}/confirm").json()
    assert not v["ready"] and v["blocking"]
    assert c.post(f"/api/jobs/{j}/confirm", json={}, headers=H).status_code == 409
    t = c.put(f"/api/jobs/{j}/title", json={"title": "A title I chose myself"}, headers=H).json()
    assert t["titles"]["selected"] == "A title I chose myself"
    assert c.put(f"/api/jobs/{j}/thumbnail", json={"file": "../x"}, headers=H).status_code == 422
    assert c.put(f"/api/jobs/{j}/thumbnail", json={"file": "thumb-1-h.jpg"},
                 headers=H).status_code == 404
    assert c.get(f"/api/jobs/{j}/thumbnails/thumb-1-h.jpg").status_code == 404
    d = c.get(f"/api/jobs/{j}").json()
    assert d["category"] == "WHEN" and d["one_click"] is False
    assert c.put(f"/api/jobs/{j}/options", json={"sfx": False}, headers=H).json()[
        "options"]["sfx"] is False
    assert json.dumps(v)


def test_a_silent_robots_txt_cannot_stop_the_queue(monkeypatch):
    import io
    import urllib.error
    import urllib.request

    from faceless_studio import evidence
    seen = {}

    def answer(value):
        def urlopen(req, timeout=None):
            seen["timeout"] = timeout
            if isinstance(value, Exception):
                raise value
            return io.BytesIO(value)
        monkeypatch.setattr(urllib.request, "urlopen", urlopen)
        monkeypatch.setattr(evidence, "_ROBOTS", {})
        return evidence.robots_allowed("https://example.org/a", "bot")
    assert answer(b"User-agent: *\nDisallow: /private") and seen["timeout"] == 10
    assert not answer(b"User-agent: *\nDisallow: /")
    assert not answer(TimeoutError("silent"))
    assert not answer(urllib.error.HTTPError("u", 403, "no", {}, None))
    assert answer(urllib.error.HTTPError("u", 404, "none", {}, None))
    assert not answer(urllib.error.HTTPError("u", 500, "down", {}, None))
