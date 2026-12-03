"""5WKnow Stage B2 (evidence gate) and Stage C (scene plan, topic pairs) — offline."""

from __future__ import annotations

import json

import pytest
from conftest import needs_ffmpeg

from faceless_studio.evidence import check_evidence, reference_sources, reputable, site_of, supports
from faceless_studio.scene_plan import chapter_lines, plan_scenes, validate_plan, with_timing
from faceless_studio.schemas import (
    Research,
    Scene,
    SceneTiming,
    Script,
    ScriptClaim,
    Source,
    VoiceTiming,
)
from faceless_studio.util import ValidationFailed

ARTICLE = ("Karl Schwarzschild found the first exact solution of Einstein's equations in 1916. "
           "John Wheeler popularised the term black hole in 1967. The event horizon marks the "
           "boundary beyond which light cannot escape.")


def _research(*texts: tuple[str, str, str]) -> Research:
    return Research(topic="t", sources=[Source(id=i, url=u, title=f"T{i}", excerpt=x)
                                        for i, u, x in texts])


def test_sites_and_reputable_hosts():
    assert site_of("https://en.wikipedia.org/wiki/X") == "wikipedia.org"
    assert site_of("https://news.bbc.co.uk/a") == "bbc.co.uk"
    assert site_of("https://www.nasa.gov/x") == "nasa.gov"
    assert site_of("https://doi.org/10.1103%2FPhysRev.55.374") == "doi:10.1103/physrev.55.374"
    assert site_of("https://doi.org/10.1038/217709a0") != site_of("https://doi.org/10.1/x")
    assert reputable("https://science.nasa.gov/x") and reputable("https://doi.org/10.1/x")
    assert reputable("https://www.physics.ox.ac.uk/a")
    assert not reputable("https://someblog.com/x") and not reputable("https://en.wikipedia.org/x")


def test_word_overlap_support():
    ok, _ = supports("Schwarzschild found the first exact solution in 1916.", ARTICLE)
    assert ok
    ok, why = supports("Schwarzschild found the solution in 1915.", ARTICLE)
    assert not ok and "1915" in why
    ok, why = supports("Stephen Hawking coined the term black hole.", ARTICLE)
    assert not ok  # V2: no single passage names Hawking (reason wording changed)


def _script(claims: list[tuple[str, str]], narration: str) -> Script:
    return Script(title="Black holes", hook="h",
                  scenes=[Scene(id="s01", narration=narration)],
                  claims=[ScriptClaim(id=i, text=t, source_ids=["W1"]) for i, t in claims])


def test_gate_needs_two_independent_sites_and_covered_numbers():
    image = "The Event Horizon Telescope released the first image of a black hole in 2019."
    r = _research(("W1", "https://en.wikipedia.org/wiki/Black_hole", ARTICLE),
                  ("E1", "https://www.nasa.gov/bh", "In 1916 Karl Schwarzschild found the first "
                   "exact solution to Einstein's equations of general relativity."),
                  ("E2", "https://www.nasa.gov/eht", image),
                  ("E3", "https://science.nasa.gov/eht", image))  # same site as E2
    sc = _script([("C1", "Schwarzschild found the first exact solution in 1916."),
                  ("C2", "The Event Horizon Telescope released the first image in 2019.")],
                 "In 1916 Schwarzschild found it. In 2019 we saw one. About 100 years.")
    rep = check_evidence(sc, r)
    by = {c.claim_id: c for c in rep.claims}
    assert by["C1"].status == "verified" and by["C1"].sites == ["nasa.gov", "wikipedia.org"]
    assert by["C2"].status == "single_source"  # two pages, but both on nasa.gov
    assert by["C2"].supported_by == ["E2", "E3"]
    assert rep.status == "insufficient" and rep.uncovered_numbers == ["100"]
    # the owner marks a source primary (with the reason) → its single-site claim passes
    r.sources[2].notes = "PRIMARY: NASA's own mission page"
    assert {c.claim_id: c.status for c in check_evidence(sc, r).claims}["C2"] == "primary"


def test_gate_fails_closed_without_claims():
    rep = check_evidence(_script([], "No numbers here."), _research())
    assert rep.status == "insufficient" and "no claims" in rep.problems[0]


def test_reference_sources_respects_robots_and_sites():
    r = _research(("W1", "https://en.wikipedia.org/wiki/Black_hole", ARTICLE))
    r.sources[0].title = "Black hole (Wikipedia)"
    fetched = []

    def fetch(url, sid, topic, max_chars):
        fetched.append(url)
        return Source(id=sid, url=url, title="t", excerpt=ARTICLE * 3)

    links = ["https://someblog.com/a", "https://www.nasa.gov/blocked",
             "https://science.nasa.gov/ok", "https://www.esa.int/a", "https://www.esa.int/b"]
    out, log = reference_sources(r, "black holes", max_new=3, fetch=fetch,
                                 refs=lambda title: links,
                                 allowed=lambda u: "blocked" not in u, pause_s=0)
    assert {s.url.host for s in out} == {"science.nasa.gov", "www.esa.int"}  # one per site
    assert "https://someblog.com/a" not in fetched and any("robots" in x for x in log)
    assert out[0].id == "E1" and "Cited by" in out[0].notes


def _long_script() -> Script:
    texts = ["Who first described black holes?",
             "In 1916 Karl Schwarzschild solved Einstein's equations.",
             "Light cannot escape the event horizon, the boundary around it.",
             "In 1967 John Wheeler popularised the name black hole.",
             "About 2,500 scientists worked on the first image.",
             "In 2019 the Event Horizon Telescope showed the first picture.",
             "So the answer is: many people, over a century of work."]
    return Script(title="Black holes", hook="h",
                  scenes=[Scene(id=f"s{i:02d}", narration=t) for i, t in enumerate(texts, 1)])


def test_plan_types_and_verbatim_text():
    sc = _long_script()
    plan = plan_scenes(sc, "short", "WHO", "Who helped establish our understanding of black "
                       "holes?", "2026-12-02-who", "2026-12-02")
    types = [s.type for s in plan.scenes]
    assert types[0] == "QuestionReveal" and types[-1] == "AnswerReveal"
    assert "Timeline" in types and "BigNumber" in types
    tl = next(s for s in plan.scenes if s.type == "Timeline").props["events"]
    assert [e["year"] for e in tl] == ["1916", "1967", "2019"]
    big = next(s for s in plan.scenes if s.type == "BigNumber").props
    assert big["value"] == "2,500"
    narration = " ".join(s.narration for s in sc.scenes)
    for s in plan.scenes:  # every on-screen text comes from the script (or the question)
        if s.type == "FactCard":
            assert s.props["text"].rstrip("…") in narration
    assert plan.outro.slogan == "Five Questions. Five Answers. Every Day."


def test_decades_join_the_timeline_and_dois_are_decoded(monkeypatch):
    from faceless_studio import research
    from faceless_studio.scene_plan import _year_events
    sc = Script(title="Black holes", hook="h", scenes=[
        Scene(id="s01", narration="In 1916 Einstein published."),
        Scene(id="s02", narration="By the 1960s physicists agreed."),
        Scene(id="s03", narration="In the 1970s Cygnus X-1 was found.")])
    assert [y for _s, y, _l in _year_events(sc)] == ["1916", "1960", "1970"]
    seen = []

    class _R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b'{"message": {"title": ["T"]}}'

    def fake_open(req, timeout):
        seen.append(req.full_url)
        return _R()

    monkeypatch.setattr("urllib.request.urlopen", fake_open)
    research.fetch_doi("https://doi.org/10.1103%2FPhysRev.55.374", "E1")
    assert seen == ["https://api.crossref.org/works/10.1103/PhysRev.55.374"]


def test_subject_must_appear_as_a_phrase():
    from faceless_studio.research import mentions_subject
    varo = "Remedios Varo met the painter Victor Brauner; she later married Walter Gruen."
    assert not mentions_subject("Victor Gruen", varo)
    assert mentions_subject("Victor Gruen", "Victor Gruen designed Southdale Center.")
    assert mentions_subject("black holes", "A black hole is a region of spacetime.")
    assert not mentions_subject("black holes", "A hole in the ground; black paint.")
    assert mentions_subject("Black Friday (shopping)", "Black Friday is the day after...")


def test_ordinals_are_not_big_numbers():
    from faceless_studio.scene_plan import _number_in
    assert _number_in("In the 18th century John Michell imagined dark stars.") is None
    assert _number_in("It is 4.3 million times the mass of the Sun.") == (
        "4.3", "million times the mass of the Sun")
    assert _number_in("About 40% of them.") == ("40%", "of them")


def test_plan_validation_rejects_bad_data():
    plan = plan_scenes(_long_script(), "short", "WHO", "Who described black holes?").model_dump()
    bad = json.loads(json.dumps(plan))
    bad["scenes"][1]["type"] = "Explosion"
    with pytest.raises(ValidationFailed, match="unknown scene type"):
        validate_plan(bad)
    bad = json.loads(json.dumps(plan))
    bad["scenes"][1]["props"] = {"text": "x" * 500}
    with pytest.raises(ValidationFailed):
        validate_plan(bad)
    bad = json.loads(json.dumps(plan))
    bad["scenes"][0].update(start_frame=0, end_frame=100)
    bad["scenes"][1].update(start_frame=50, end_frame=120)  # overlaps
    with pytest.raises(ValidationFailed, match="non-overlapping"):
        validate_plan(bad)


def test_long_chapters_from_measured_timing():
    sc = _long_script()
    plan = plan_scenes(sc, "long", "WHO", "Who described black holes?")
    assert [c.title for c in plan.chapters][0] == "The question"
    starts = [0, 12, 30, 45, 61, 80, 95]
    vt = VoiceTiming(provider="t", voice="v", model="m", sample_rate=24000, duration=110,
                     scenes=[SceneTiming(scene_id=s.id, start=st, speech_end=st + 5, end=st + 6,
                                         audio_file="a", text=s.narration)
                             for s, st in zip(sc.scenes, starts, strict=True)])
    timed = with_timing(plan, vt, 30)
    assert timed.scenes[1].start_frame == 360
    plan_ch = chapter_lines(timed)
    assert plan_ch[0].startswith("0:00 The question") and plan_ch[-1].startswith("1:35")
    assert len(plan_ch) >= 3


@needs_ffmpeg
def test_topic_pair_shares_research_and_renders_animated(pipeline, tmp_path, short_script,
                                                         research_file, small_limits, tone_tts):
    from faceless_studio.topics import get_topic, import_plan
    pl = small_limits(pipeline)
    pl.s.long.hard_words_min, pl.s.long.min_estimated_s = 5, 1
    cats = ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]
    plan_file = tmp_path / "topics.json"
    plan_file.write_text(json.dumps({"days": [{"date": "2026-12-02", "topics": [
        {"category": c, "topic_id": f"2026-12-02-{c.lower()}", "domain": "Test",
         "subject": "s", "question": f"{c.title()} question number one here?"}
        for c in cats]}]}))
    import_plan(pl.studio.db, plan_file)
    jobs = pl.make_pair("2026-12-02-who")
    assert pl.make_pair("2026-12-02-who") == jobs  # idempotent
    for x in jobs.values():
        assert pl.uses_photos(x)  # on for new topics
        pl.set_job_options(x, photos=False)  # this test stays offline
    assert pl.shape(jobs["long"]) == "long" and pl.shape(jobs["short"]) == "short"
    assert get_topic(pl.studio.db, "2026-12-02-who")["status"] == "researching"
    pl.set_research(jobs["short"], research_file)
    assert pl.share_research(jobs["short"], jobs["long"])
    j = jobs["short"]
    pl.draft(j, script_file=short_script)
    rep = pl.evidence(j)  # one test source: not enough for the gate
    assert rep["status"] == "insufficient"
    assert get_topic(pl.studio.db, "2026-12-02-who")["research_status"] == "insufficient"
    pl.approve_script(j, "t", acknowledge_flags=True)
    pl.voice(j, tts=tone_tts)
    pl.assets(j)
    m = pl.manifest(j)
    assert all(a.graphic and a.provider.startswith("scene:") for a in m.scenes)
    assert m.scenes[0].graphic["type"] == "QuestionReveal"
    assert pl.scene_plan(j).category == "WHO"
    pl.approve_assets(j, "t")
    pl.subtitles(j, approximate=True)
    o = pl.render(j)  # FFmpeg renderer in tests: the still fallback cards
    assert o.details["validation_ok"], o.details


def test_timeline_events_never_misdate():
    """Cyber Monday regression: no label from another year's figure, no duplicate years,
    no fragment of the previous sentence, nothing under a "before 2000" year."""
    from faceless_studio.scene_plan import _year_events
    sc = Script(title="Cyber Monday", hook="h", scenes=[Scene(id=i, narration=t) for i, t in [
        ("s02", "It is huge every year—but it’s less than 20 years old. This marketing event "
                "began in 2005."),
        ("s03", "Ellen Davis of the National Retail Federation created the term on November "
                "28, 2005."),
        ("s05", "Online sales grew from $2.65 billion in 2014 to $6.59 billion by 2017."),
        ("s06", "In 2003, Tony Valado had already noticed the spike."),
        ("s07", "Before 2000, nobody shopped online on that day."),
        ("s08", "By 2011, about 80% of online retailers in Canada joined in.")]])
    ev = _year_events(sc)
    assert [y for _s, y, _l in ev] == ["2005", "2003", "2011"]
    labels = dict((y, lab) for _s, y, lab in ev)
    assert labels["2005"] == "This marketing event began"
    assert labels["2003"].startswith("Tony Valado")
    assert labels["2011"].startswith("About 80% of online retailers")
    assert all(len(lab) <= 46 for lab in labels.values())
