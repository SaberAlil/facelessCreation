"""Second sources for figure claims (V2 §11): follow Wikipedia's citations for the block
that states the claim's figures; rounding to written decimals; ppm ↔ %; thin spaces."""

from __future__ import annotations

from faceless_studio import quantities as Q
from faceless_studio.evidence import assess, cited_urls, figure_sources
from faceless_studio.schemas import Research, Source

PAGE = """
<p>The Moon orbits at 384<span style="margin-left:.25em;">399</span>&#160;km on average.<sup>
<a href="#cite_note-W06-1">[1]</a></sup> It is pale.</p>
<table><caption>Air<sup><a href="#cite_note-Allen-5">[5]</a></sup></caption>
<tr><th>Gas</th><th>%</th></tr>
<tr><td>Nitrogen</td><td>78.084%</td></tr></table>
<ol class="references">
<li id="cite&#95;note-W06-1"><span class="reference-text"><style>.x{a:b}</style>
<a href="#CITEREFWieczorek2006">Wieczorek 2006</a>, p. 3.</span></li>
<li id="cite&#95;note-Allen-5"><span class="reference-text">
<a rel="nofollow" class="external text" href="https://www.nasa.gov/air">Air facts</a></span></li>
</ol>
<cite id="CITEREFWieczorek2006">Wieczorek (2006). <a href="https://doi.org/10.2138%2Frmg.2006.60.3">
doi</a></cite>
"""


def test_cited_urls_follow_footnotes_and_tables():
    assert cited_urls(PAGE, "The Moon is on average 384,399 km away.") == [
        "https://doi.org/10.2138%2Frmg.2006.60.3"]
    assert cited_urls(PAGE, "Air is 78.084% nitrogen.") == ["https://www.nasa.gov/air"]
    assert cited_urls(PAGE, "The Moon is 400,000 km away.") == []  # other figure: nothing


def test_rounding_ppm_and_thin_spaces():
    def m(a, b):
        return Q.matches(Q.parse(a)[0], Q.parse(b)[0])[0]
    assert m("78.08%", "78.084%") and m("0.93%", "9,340 ppm") and m("20.95%", "20.946%")
    assert not m("1.5 million", "1,520,000")  # 1.3 % off: not a rounding
    assert not m("300", "317") and not m("3.14", "314") and not m("0.93%", "0.97%")
    assert Q.parse("384 399 km")[0].value == 384_399_000
    verdict, _, _ = assess("Dry air contains 78.08% nitrogen and 20.95% oxygen.",
                           "Dry air contains 78.084% nitrogen and 20.946% oxygen.")
    assert verdict == "supports"


def test_figure_sources_adds_reputable_cited_pages():
    research = Research(topic="t", sources=[Source(
        id="W1", url="https://en.wikipedia.org/wiki/Moon", title="Moon (Wikipedia)",
        excerpt="x")])
    fetched = []

    def fetch(url, sid, topic, max_chars):
        fetched.append(url)
        return Source(id=sid, url=url, title="Paper", excerpt="The Moon is 384,399 km away.")
    new, log = figure_sources(research, [("C1", "The Moon is 384,399 km away.")],
                              {"wikipedia.org"}, html_for=lambda t: PAGE, fetch=fetch,
                              allowed=lambda u: True, pause_s=0)
    assert [s.id for s in new] == ["F1"] and "doi.org" in str(new[0].url)
    assert "claim C1" in new[0].notes
    # robots.txt refusal and already-used sites are respected
    new, log = figure_sources(research, [("C1", "The Moon is 384,399 km away.")],
                              {"wikipedia.org"}, html_for=lambda t: PAGE, fetch=fetch,
                              allowed=lambda u: False, pause_s=0)
    assert new == [] and any("robots" in x for x in log)


def test_strengthen_evidence_updates_both_videos(pipeline, tmp_path, monkeypatch):
    import json

    from faceless_studio import evidence as E
    from faceless_studio.schemas import Scene, Script, ScriptClaim
    from faceless_studio.topics import get_topic, import_plan
    from faceless_studio.util import write_json
    pl = pipeline
    day = "2026-12-02"
    f = tmp_path / "plan.json"
    f.write_text(json.dumps({"days": [{"date": day, "topics": [
        {"category": c, "topic_id": f"{day}-{c.lower()}", "domain": "Space", "subject": "Moon",
         "question": f"{c.title()} is question {c} about the Moon here?"}
        for c in ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]]}]}))
    import_plan(pl.studio.db, f)
    jobs = pl.make_pair(f"{day}-what")
    claim = "The Moon is on average 384,399 km away from Earth."
    for j in jobs.values():
        write_json(pl.paths(j).research, {"topic": "t", "sources": [
            {"id": "W1", "url": "https://en.wikipedia.org/wiki/Moon", "title": "Moon (Wikipedia)",
             "excerpt": claim}]})
        write_json(pl.paths(j).script, Script(
            title="Moon", hook="h", scenes=[Scene(id="s01", narration=claim)],
            claims=[ScriptClaim(id="C1", text=claim, source_ids=["W1"])]).model_dump())
    monkeypatch.setattr(pl.s.research, "full_text_evidence", False)
    monkeypatch.setattr(E, "wikipedia_html", lambda t: PAGE)
    monkeypatch.setattr(E, "robots_allowed", lambda u, agent=None: True)

    def fetch(url, sid, topic="", max_chars=4000):
        return Source(id=sid, url=url, title="Lunar paper", excerpt=claim)
    monkeypatch.setattr(E, "fetch_any", fetch)
    monkeypatch.setattr(E.time, "sleep", lambda s: None)
    # the defaults were bound at import: pass the fakes through figure_sources' globals
    orig = E.figure_sources
    monkeypatch.setattr(E, "figure_sources", lambda *a, **k: orig(
        *a, **{**k, "html_for": E.wikipedia_html, "fetch": fetch,
               "allowed": lambda u: True, "pause_s": 0}))
    assert pl.evidence(jobs["short"])["status"] == "insufficient"  # one site
    r = pl.strengthen_evidence(jobs["short"])
    assert r["status"] == "verified" and r["added"]
    for j in jobs.values():  # shared research stays shared
        assert any(s.id == "F1" for s in pl.research(j).sources)
    assert pl.evidence_state(jobs["long"])["status"] == "verified"
    assert get_topic(pl.studio.db, f"{day}-what")["research_status"] == "verified"


def test_cited_page_without_the_figures_is_not_added():
    research = Research(topic="t", sources=[Source(
        id="W1", url="https://en.wikipedia.org/wiki/Moon", title="Moon (Wikipedia)",
        excerpt="x")])

    def fetch(url, sid, topic, max_chars):
        return Source(id=sid, url=url, title="The Lunar Interior",
                      excerpt="No abstract available: use the title only.")
    new, log = figure_sources(research, [("C1", "The Moon is 384,399 km away.")],
                              {"wikipedia.org"}, html_for=lambda t: PAGE, fetch=fetch,
                              allowed=lambda u: True, pause_s=0)
    assert new == [] and any("does not state the figures" in x for x in log)
