"""Web search of the question, reading numbers aloud, direct script writing, steps that run
side by side."""

from __future__ import annotations

import json
import threading
import time

import httpx
import pytest

from faceless_studio import providers, script_quality, speech, websearch
from faceless_studio.config import LLMConfig, ResourceConfig
from faceless_studio.evidence import check_evidence
from faceless_studio.providers.llm import OllamaScriptProvider, warm
from faceless_studio.schemas import Research, Scene, Script, ScriptClaim, Source
from faceless_studio.util import FacelessError


# ----------------------------------------------------------------- speech
@pytest.mark.parametrize(("text", "said"), [
    ("World War II ended.", "World War Two ended."),
    ("Queen Elizabeth II's reign", "Queen Elizabeth the Second's reign"),
    ("CompactFlash Type II cards", "CompactFlash Type Two cards"),
    ("Henry V and Louis XIV met", "Henry the Fifth and Louis the Fourteenth met"),
    ("John D. Rockefeller III", "John D. Rockefeller the Third"),
    ("in the XX century", "in the twentieth century"),
    ("from the XV to XVII century", "from the fifteenth to seventeenth century"),
    ("Super Bowl LIV", "Super Bowl Fifty-Four"),
    ("II is here", "two is here"),
    ("40–75% of species", "40 to 75 percent of species"),
    ("5MB at 100 km/h", "5 megabytes at 100 kilometers per hour"),
    ("20 °C over 5 km²", "20 degrees Celsius over 5 square kilometers"),
])
def test_numbers_are_read_as_numbers(text, said):
    assert speech.spoken(text) == said


@pytest.mark.parametrize("text", [
    "I think I know what I want.", "an IV drip", "XX chromosomes", "Malcolm X spoke",
    "Vitamin C and Vitamin D", "Cygnus X-1 emits X-rays", "MIX and CIVIL", "Type-2 diabetes"])
def test_letters_stay_letters(text):
    assert speech.spoken(text) == text


def test_the_voice_gets_the_spoken_text_and_captions_keep_the_script(settings, tmp_path, tone_tts):
    from faceless_studio import voice
    from faceless_studio.jobs import Studio
    s = settings
    s.fivew.short.min_s = 0
    said = []
    real = tone_tts.synthesize
    tone_tts.synthesize = lambda text, out: (said.append(text), real(text, out))
    studio = Studio(s)
    j = studio.create_job("War").id
    sc = Script(title="The war", scenes=[Scene(id="s1", narration="World War II began here.")])
    vt, _ = voice.synthesize_narration(s, studio.paths(j), sc, tone_tts)
    assert said == ["World War Two began here."]
    assert vt.scenes[0].text == "World War II began here."


# ------------------------------------------------------------- web search
PAGE = "".join(f'<a rel="x" class="result__a" href="//duckduckgo.com/l/?uddg={u}&amp;r=1">{t}</a>'
               for t, u in [("Ad", "https%3A%2F%2Fduckduckgo.com%2Fy.js%3Fad"),
                            ("One", "https%3A%2F%2Fone.com%2Fa"),
                            ("Two <b>x</b>", "https%3A%2F%2Ftwo.org%2Fb")])


def test_search_is_cached_spaced_and_stops_at_a_challenge(tmp_path):
    clock, calls, slept = [1000.0], [], []

    def get(q):
        calls.append(q)
        return (200, PAGE) if len(calls) < 3 else (202, "challenge")

    def search(q):
        return websearch.search(q, tmp_path, tmp_path / "locks", get, lambda: clock[0],
                                slept.append)
    res, _ = search("who?")
    assert res == [("One", "https://one.com/a"), ("Two x", "https://two.org/b")]
    clock[0] = time.time()  # cache age is the file's
    assert search("who?")[0] == res and len(calls) == 1
    search("what?")
    search("where?")
    assert slept and max(slept) <= websearch.GAP_S
    res, note = search("when?")
    assert res == [] and "resting" in note and len(calls) == 3  # not asked again for an hour


def _page(url, words="hard disk drive history and the team that made it ", n=30):
    return Source(id="x", url=url, title="Hard disk drive", excerpt=words * n)


def test_first_usable_results_are_read(tmp_path):
    results = [("v", "https://www.youtube.com/watch"), ("a", "https://blocked.com/a"),
               ("w", "https://en.wikipedia.org/wiki/X"), ("b", "https://short.com/b"),
               ("c", "https://mirror.com/c"), ("d", "https://good.com/d"),
               ("e", "https://www.nasa.gov/e"), ("f", "https://other.com/f")]
    wiki = Source(id="W1", url="https://en.wikipedia.org/wiki/HDD", title="HDD",
                  excerpt="the encyclopedia text about the drive and the people who made it " * 20)

    def fetch(url, sid, topic, max_chars):
        if "short" in url:
            return Source(id=sid, url=url, title="t", excerpt="hard disk drive")
        if "mirror" in url:
            return Source(id=sid, url=url, title="disk drive", excerpt=wiki.excerpt)
        kind = url.split("//")[1][:4]
        return _page(url, f"hard disk drive {kind} page says {kind} things about {kind} people ")\
            .model_copy(update={"id": sid})
    out, notes = websearch.web_sources("Who?", "hard disk drive", results, [wiki], 3, fetch=fetch,
                                       allowed=lambda u: "blocked" not in u)
    assert [s.url.host for s in out] == ["www.nasa.gov", "good.com", "other.com"]
    assert not out[0].notes.startswith("WEB:") and out[1].notes.startswith("WEB:")
    text = " ".join(notes)
    assert "robots.txt" in text and "too little" in text and "copies another" in text


def test_two_unknown_websites_confirm_nothing():
    claim = "The first hard disk drive was built by IBM engineers."
    src = [Source(id=f"G{i}", url=f"https://site{i}.com", title="t", excerpt=claim,
                  notes="WEB: x") for i in (1, 2)]
    sc = Script(title="Drives", scenes=[Scene(id="s1", narration=claim, claim_ids=["C1"])],
                claims=[ScriptClaim(id="C1", text=claim, source_ids=["G1"])])
    rep = check_evidence(sc, Research(sources=src))
    assert rep.claims[0].status == "single_source"
    src[1].notes = "Result 2"  # a trusted site
    assert check_evidence(sc, Research(sources=src)).claims[0].status == "verified"


# ------------------------------------------------------------------ script
def test_sentences_the_sources_do_not_back_are_left_out():
    texts = ["IBM built the 350 drive in 1956 with 50 disks. It stored 3.75 MB."]
    prose = ("IBM built it in 1956 with 50 disks. The disks were 500 feet long.\n\n"
             "We cannot confirm who built it. It began in 1933.")
    assert script_quality.repair(prose, texts, 0) == "IBM built it in 1956 with 50 disks."
    assert script_quality.meta_sentences("The research does not name the team.")
    assert not script_quality.meta_sentences("He led the research center in San Jose.")
    assert script_quality.drop_repeats(
        "The drive was built by IBM in San Jose. It weighed a ton.",
        "The drive was built by IBM in San Jose.") == ""  # "It" hangs without it
    assert script_quality.drop_repeats("The drive was built by IBM in San Jose. Trucks moved one "
                                       "ton.", "The drive was built by IBM in San Jose.") == \
        "Trucks moved one ton."
    facts = ["IBM built the drive in San Jose with fifty spinning disks and moving arms",
             "Reynold Johnson led engineers who tested drums, wires and magnetic tape loops",
             "Customers rented the cabinet monthly because buying cost thousands of dollars"]
    assert script_quality.grounded("Johnson led engineers testing drums. Aliens landed near "
                                   "Chicago during summer holidays.", facts, "Who built it?") == \
        "Johnson led engineers testing drums."


def test_animated_scripts_need_two_short_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(providers.llm, "query_gpu", lambda: None)
    asked = []

    def ollama(req: httpx.Request) -> httpx.Response:
        p = req.url.path
        if p == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:4b"}]})
        if p != "/api/chat":
            return httpx.Response(200, json={"models": []})
        fmt = json.loads(req.content)["format"]["properties"]
        asked.append(list(fmt))
        content = {"paragraphs": ["IBM engineers made the first drive.", "Was it big? It was huge.",
                                  "Reynold Johnson led the team in California."]} \
            if "paragraphs" in fmt else {
                "title": "at most 70 characters", "youtube_description": "IBM engineers made it.",
                "tiktok_caption": "The first drive was huge.", "instagram_caption": "x",
                "hashtags": ["#IBM", "#nospaces", "drive"]}
        return httpx.Response(200, json={"message": {"content": json.dumps(content)}})
    prov = OllamaScriptProvider(LLMConfig(host="http://ollama.test"), ResourceConfig(),
                                tmp_path / "locks", transport=httpx.MockTransport(ollama))
    r = Research(sources=[Source(id="W1", title="Drive", excerpt="IBM engineers made the first "
                                 "drive. Reynold Johnson led the team in California.")])
    sc = prov.generate("Who made the drive?", r, "C", 15, 22, light=True)
    assert len(asked) == 2 and "scenes" not in str(asked)  # text, posts
    assert sc.provider_meta["answers"] is True
    assert sc.title == "Who made the drive?"  # the model echoed its task
    assert sc.platform.hashtags == ["#drive"]
    texts = [c.text for c in sc.claims]
    assert "IBM engineers made the first drive." in texts and "Was it big?" not in texts
    assert sc.claims[0].source_ids == ["W1"]


def test_the_model_is_loaded_once_for_a_video(tmp_path, monkeypatch):
    monkeypatch.setattr(providers.llm, "query_gpu", lambda: None)
    unloads = []
    monkeypatch.setattr(OllamaScriptProvider, "unload", lambda self, wait_s=15.0:
                        (unloads.append(1), True)[1])
    monkeypatch.setattr(OllamaScriptProvider, "ensure_model", lambda self: None)
    cfg, res = LLMConfig(host="http://ollama.test"), ResourceConfig()
    with warm(cfg, res, tmp_path):
        for _ in range(3):
            with OllamaScriptProvider(cfg, res, tmp_path)._session(None, "x"):
                pass
        assert not unloads
    assert len(unloads) == 1
    with OllamaScriptProvider(cfg, res, tmp_path)._session(None, "x"):
        pass
    assert len(unloads) == 2


# ------------------------------------------------------------ side by side
def test_steps_run_side_by_side_with_their_job(pipeline):
    from faceless_studio.pipeline import side_by_side
    j = pipeline.studio.create_job("A topic").id
    pipeline.make_long(j)
    seen, both = [], threading.Barrier(2, timeout=10)

    def step():
        both.wait()  # only passes when both run at the same time
        seen.append((pipeline.s.render.width, pipeline.progress is report))

    def report(*a):
        pass
    pipeline.progress = report
    real = type(pipeline).paths
    assert real
    from faceless_studio import pipeline as mod
    token = mod._JOB_SETTINGS.set((pipeline, j, pipeline.settings_for(j)))
    try:
        side_by_side(step, step)
    finally:
        mod._JOB_SETTINGS.reset(token)
        pipeline.progress = None
    assert seen == [(1920, True), (1920, True)]

    def fail():
        raise FacelessError("first")
    done = []
    with pytest.raises(FacelessError, match="first"):
        side_by_side(fail, lambda: done.append(1))
    assert done


def test_two_videos_are_made_at_the_same_time(settings):
    from faceless_studio.api import Worker
    w = Worker()
    both = threading.Barrier(2, timeout=10)
    tasks = [w.submit(f"j{i}", "make", lambda: both.wait() >= 0) for i in range(2)]
    w.wait_idle(15)
    assert [t.status for t in tasks] == ["done", "done"]


# ------------------------------------------------------- answering the question
HDD = Research(sources=[
    Source(id="W1", title="Hard disk drive", excerpt=(
        "By 1986, 10 MB was the most commonly used hard disk size in corporate computers. "
        "Helium drives are completely sealed and do not have a breather port at all. "
        "The first drive was developed by an IBM San Jose team led by Reynold Johnson in 1956.")),
    Source(id="W2", title="Microdrive", excerpt="The Microdrive concept was created by two "
           "researchers at the Almaden laboratory.")])


def test_sentences_that_answer_the_question_reach_the_writer():
    from faceless_studio import answers
    q = "Who helped develop the hard disk drive?"
    keys = answers.key_sentences(HDD, q)
    assert "Reynold Johnson" in keys[0][1] and keys[0][0] == "W1"
    told = answers.brief(keys, q)
    assert "Reynold Johnson" in told and q in told
    assert answers.kind("Why does it rain?") == "WHY" and answers.brief([], q) == ""


def test_the_narration_must_state_the_answer():
    from faceless_studio import answers
    q = "Who helped develop the hard disk drive?"
    keys = answers.key_sentences(HDD, q)
    right = "Drives are everywhere. Reynold Johnson led the IBM team in San Jose. It was big."
    assert answers.states_answer(right, keys, q)
    assert "Reynold Johnson" in answers.given(right, keys)
    assert not answers.states_answer("Microdrives were replaced by flash memory.", keys, q)
    r = Research(sources=[Source(id="W1", title="Cyber Monday", excerpt=(
        "Cyber Monday started in 2005 when online shops named the first sales day."))])
    q = "When did Cyber Monday start?"
    k = answers.key_sentences(r, q)
    assert answers.states_answer("It began in 2005.", k, q)
    assert not answers.states_answer("It began in 2011.", k, q)
    assert answers.states_answer("Anything.", [], q)  # nothing to compare with


def test_a_related_thing_is_not_the_subject():
    from faceless_studio import research as R
    from faceless_studio.util import FacelessError as FE

    def none(*a, **k):
        raise FE("not found")

    def search(query, **k):
        return [Source(id="x", url="https://en.wikipedia.org/wiki/Microdrive", title="Microdrive "
                       "(Wikipedia)", excerpt="A hard disk drive for cameras."),
                Source(id="y", url="https://en.wikipedia.org/wiki/HDD2",
                       title="Hard disk drive failure (Wikipedia)", excerpt="hard disk drive")]
    got = R.subject_sources("hard disk drive", "Who?", "WHO", fetch=none, search=search)
    assert [s.title for s in got] == ["Hard disk drive failure (Wikipedia)"]
    only = R.subject_sources("hard disk drive", "Who?", "WHO", fetch=none,
                             search=lambda *a, **k: search("")[:1])
    assert [s.id for s in only] == ["W1"]  # better than nothing


def test_a_script_that_does_not_answer_is_written_again_with_new_sources(pipeline, monkeypatch):
    from faceless_studio import one_click, titles
    pl = pipeline
    j = pl.studio.create_job("Who helped develop the hard disk drive?").id
    from faceless_studio.util import write_json
    write_json(pl.paths(j).research, HDD.model_dump(mode="json"))
    pl.s.research.web_results = 3
    calls = []
    good = {"ok": False}

    def draft(job_id, use_llm=True):
        calls.append("draft")
        answered = good["ok"]
        write_json(pl.paths(j).script, Script(
            title="Drives", provider="ollama:qwen3:4b", provider_meta={"answers": answered},
            scenes=[Scene(id="s1", narration="Microdrives were small.")]).model_dump(mode="json"))

    def research(job_id, force=False):
        calls.append("search")
        good["ok"] = calls.count("search") > 1
    monkeypatch.setattr(pl, "draft", draft)
    monkeypatch.setattr(pl, "prepare_research", research)
    monkeypatch.setattr(pl, "write_hooks", lambda j: None)
    monkeypatch.setattr(titles, "llm_titles", lambda *a: [])
    pl.s.script.hard_words_min, pl.s.script.min_estimated_s, pl.s.script.min_scenes = 1, 0, 1
    assert not pl.searched(j)
    one_click.write(pl, j)  # old sources: looked up again first
    assert calls == ["search", "draft"]
    assert one_click._script_gate(pl, j, 0) is True  # not the answer: searched and rewritten
    assert calls == ["search", "draft", "search", "draft"]
    assert one_click._script_gate(pl, j, 1) is False and pl.approval_valid(j, "script")
    # never answered: made anyway, with a warning next to Confirm
    good["ok"] = False
    draft(j)
    assert one_click._script_gate(pl, j, one_click.MAX_REWRITES) is False
    assert "may not answer" in pl.confirm_view(j)["warnings"][0]
    # the owner's own sources are never replaced
    r = HDD.model_copy(deep=True)
    r.sources[0].id = "S1"
    write_json(pl.paths(j).research, r.model_dump(mode="json"))
    n = len(calls)
    pl.refresh_research(j)
    assert len(calls) == n and pl.searched(j)


def test_the_owners_source_is_read_first(pipeline, monkeypatch, tmp_path):
    from faceless_studio import research as R
    from faceless_studio.util import write_json
    pl = pipeline
    monkeypatch.setattr(type(pl._base_s), "content_dir", property(lambda s: tmp_path))
    ref = {"topic_id": "2026-12-04-why", "extra": {"W": "WHY", "Subject": "sky"}}
    q = "Why is the sky blue?"
    j = pl.studio.create_job(q, None, "2026-12-04", ref).id
    write_json(tmp_path / "topic_sources.json", {"2026-12-04-why": {
        "question": q, "url": "https://spaceplace.nasa.gov/blue-sky/en/"}})
    monkeypatch.setattr(R, "fetch_any", lambda url, sid, **k: Source(
        id=sid, url=url, title="Blue sky", excerpt="blue light"))
    monkeypatch.setattr(R, "subject_sources", lambda *a, **k: [
        Source(id="W1", url="https://en.wikipedia.org/wiki/Sky", title="Sky", excerpt="x")])
    pl.s.research.auto_wikipedia = True
    pl.prepare_research(j, force=True)
    assert [s.id for s in pl.research(j).sources] == ["E9", "W1"]
    assert pl._given_source(j, "Another question?", 100) == []
