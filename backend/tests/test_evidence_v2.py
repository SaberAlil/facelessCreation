"""Evidence engine V2 (master prompt V2 §9.1): quantities with meaning, passage-level
support, negation, causation and contradictions. Deliberately broken claims must fail."""

from __future__ import annotations

import pytest

from faceless_studio import quantities as Q
from faceless_studio.evidence import assess, check_evidence
from faceless_studio.schemas import Research, Scene, Script, ScriptClaim, Source


def _ok(claim: str, source: str) -> bool:
    return assess(claim, source)[0] == "supports"


@pytest.mark.parametrize("claim,source", [
    ("The value of pi starts with 3.14 digits.", "The value of pi starts with 314 digits."),
    ("The lake surface sits at -10 metres.", "The lake surface sits at 10 metres."),
    ("Prices rose by 10% that year.", "Prices rose by 10 that year."),
    ("The project cost 5 million dollars.", "The project cost 5 billion dollars."),
    ("The bridge cost $5 million to build.", "The bridge cost €5 million to build."),
    ("The trail is 10 km long in total.", "The trail is 10 miles long in total."),
    ("The tower was finished in 1889.", "The tower was finished in 1898."),
    ("The city had 1,520,000 residents.", "The city had about 1.5 million residents."),
])
def test_different_quantities_do_not_support(claim, source):
    assert not _ok(claim, source)


@pytest.mark.parametrize("claim,source", [
    ("The city had about 1.5 million residents.", "The city had 1,520,000 residents."),
    ("The city had more than 1,000 residents.", "The city had 1,200 residents in total."),
    ("The trail is 10 km long in total.", "In total, the trail is 10 kilometres long."),
    ("Prices rose by 12.5% that year.", "That year, prices rose by 12.5 per cent."),
    ("The bridge cost $5 million to build.", "It cost 5 million dollars to build the bridge."),
    ("The tower was finished in 1889 in Paris.", "In Paris, the tower was finished in 1889."),
])
def test_equivalent_quantities_support(claim, source):
    assert _ok(claim, source), assess(claim, source)


def test_quantity_parser_details():
    q = Q.parse("about 1.5 million people")[0]
    assert q.value == 1.5e6 and q.approx and q.unit == "people"
    assert Q.parse("−40 °C")[0].value == -40
    assert Q.parse("in the 1960s")[0].kind == "decade"
    assert Q.parse("in 1951")[0].kind == "year"
    assert Q.parse("10%")[0].kind == "percent" and Q.parse("$3")[0].currency == "USD"
    assert Q.keys("3.14") != Q.keys("314")


def test_negation_is_a_contradiction():
    verdict, why, _ = assess("Light cannot escape the event horizon of a black hole.",
                             "Light can escape the event horizon of a black hole.")
    assert verdict == "contradicts" and "negation" in why


def test_causation_needs_a_causal_source():
    claim = "Coffee drinking causes longer life in adults."
    assert not _ok(claim, "Coffee drinking is associated with longer life in adults.")
    assert _ok(claim, "Coffee drinking causes longer life in adults, the trial found.")


def test_statement_about_a_different_subject():
    assert not _ok("Marie Curie discovered radium in Paris.",
                   "Pierre Curie discovered radium in Paris.")


def test_scattered_words_are_not_support():
    """The words exist in the document, but not in one passage."""
    source = ("Gruen designed buildings. " + "Filler sentence about weather. " * 5 +
              "A shopping mall opened in Minnesota. " + "More filler about rivers. " * 5 +
              "The year was 1956.")
    assert not _ok("Gruen designed the first shopping mall in Minnesota in 1956.", source)
    assert _ok("Gruen designed the first shopping mall in Minnesota in 1956.",
               "Victor Gruen designed the first enclosed shopping mall, opened in "
               "Minnesota in 1956.")


def test_unsupported_claim_without_numbers_blocks():
    r = Research(topic="t", sources=[
        Source(id="A", url="https://www.nasa.gov/a", title="A", excerpt="Mars has two moons."),
        Source(id="B", url="https://www.esa.int/b", title="B", excerpt="Mars has two moons.")])
    sc = Script(title="Mars", hook="h", scenes=[Scene(id="s01", narration="Mars has rings.")],
                claims=[ScriptClaim(id="C1", text="Mars has bright rings of ice.",
                                    source_ids=["A"])])
    rep = check_evidence(sc, r)
    assert rep.status == "insufficient" and rep.claims[0].status == "unsupported"


def test_conflicting_source_blocks_even_with_two_supporters():
    good = "The Eiffel Tower was finished in 1889 in Paris."
    r = Research(topic="t", sources=[
        Source(id="A", url="https://a.edu/x", title="A", excerpt=good),
        Source(id="B", url="https://b.gov/x", title="B", excerpt=good),
        Source(id="C", url="https://c.org/x", title="C",
               excerpt="The Eiffel Tower was not finished in 1889 in Paris.")])
    sc = Script(title="Eiffel", hook="h", scenes=[Scene(id="s01", narration=good)],
                claims=[ScriptClaim(id="C1", text=good, source_ids=["A"])])
    rep = check_evidence(sc, r)
    assert rep.claims[0].status == "conflicting" and rep.claims[0].contradicted_by == ["C"]
    assert rep.status == "insufficient" and rep.claims[0].passages["A"]


def test_uncovered_names_block():
    good = "The Eiffel Tower was finished in 1889 in Paris."
    r = Research(topic="t", sources=[
        Source(id="A", url="https://a.edu/x", title="A", excerpt=good),
        Source(id="B", url="https://b.gov/x", title="B", excerpt=good)])
    sc = Script(title="Eiffel", hook="h", scenes=[Scene(
        id="s01", narration=f"{good} It was designed by Gustave Eiffel's rival, Napoleon.")],
        claims=[ScriptClaim(id="C1", text=good, source_ids=["A"])])
    rep = check_evidence(sc, r)
    assert "napoleon" in rep.uncovered_names and rep.status == "insufficient"


def test_lists_of_values_are_not_contradictions():
    claim = "Dry air contains 78.08% nitrogen, 20.95% oxygen, and 0.93% argon by mole fraction."
    table = "Atmospheric composition by volume: 78.08% nitrogen, 20.95% oxygen, argon 9340 ppm."
    verdict, why, _ = assess(claim, table)
    assert verdict == "none"  # 0.93% is not in this source: unsupported, not contradicted
    # one figure each side, same kind, different value: a real contradiction
    verdict, why, _ = assess("The tower cost $5 million to build in Paris.",
                             "The tower cost $7 million to build in Paris.")
    assert verdict == "contradicts"
