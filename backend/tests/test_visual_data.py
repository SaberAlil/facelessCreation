"""Evidence-backed visual data layer (V2 §15): the 10 previously unused scene types are
planned only from verified claims, with provenance; unverified or stale evidence → none."""

from __future__ import annotations

import pytest

from faceless_studio import visual_data as V
from faceless_studio.scene_plan import plan_scenes
from faceless_studio.schemas import Scene, Script, ScriptClaim

S = ["nasa.gov", "esa.int"]


@pytest.mark.parametrize("text,kind", [
    ("Jupiter is 142,984 km wide, Saturn 120,536 km and Earth 12,742 km.", "BarChart"),
    ("In 1950 the city had 1 million people, in 1980 it had 3 million people and in 2020 "
     "it had 8 million people.", "LineChart"),
    ("Nitrogen makes up 78% of the air, oxygen 21% and argon 0.9%.", "PieChart"),
    ("The Moon is about 384,400 km from Earth, while the Sun is 150 million km away.",
     "DistanceComparison"),
    ("A blue whale weighs 150 tonnes, while an elephant weighs 6 tonnes.", "SizeComparison"),
    ("The crust is 35 km thick, the mantle 2,900 km and the outer core 2,200 km.",
     "CrossSection"),
    ("An atom is made of protons, neutrons and electrons.", "ScientificDiagram"),
    ("The Moon orbits the Earth every 27 days.", "OrbitAnimation"),
    ("Marie Curie (1867–1934) was a physicist who discovered radium.", "PortraitCard"),
])
def test_each_type_from_claim_text(text, kind):
    r = V.data_scene(text, S, "WHO")
    assert r and r[0] == kind, r


def test_values_are_exact_and_labelled():
    kind, p = V.data_scene("The Moon is about 384,400 km from Earth, while the Sun is "
                           "150 million km away.", S, "WHERE")
    assert p["a"] == {"label": "Moon", "value": 384400.0} and p["b"]["value"] == 1.5e8
    assert p["unit"] == "km" and p["to_scale"] is False  # ratio ≈ 390: not drawn to scale
    _k, pie = V.data_scene("Nitrogen makes up 78% of the air and oxygen 21%.", S, "WHAT")
    assert pie["slices"][-1] == {"label": "Other / not stated", "value": 1.0}
    assert pie["source_note"] == "nasa.gov, esa.int"  # the scene adds "Source:"


@pytest.mark.parametrize("text", [
    "The bridge cost $5 million in 1990.",            # one number: nothing to chart
    "Prices rose 60% in May and 70% in June.",          # shares of different wholes (> 100 %)
    "Mars is 6,779 km wide and 228 million km from the Sun.",  # different meanings mixed
    "It was a very old and famous building.",
])
def test_ambiguous_text_makes_no_data_scene(text):
    r = V.data_scene(text, S, "WHAT")
    assert r is None or r[0] not in ("PieChart", "SizeComparison", "BarChart"), r


def _script() -> Script:
    claims = [ScriptClaim(id="C1", text="Jupiter is 142,984 km wide, Saturn 120,536 km and "
                          "Earth 12,742 km.", source_ids=["A"]),
              ScriptClaim(id="C2", text="An atom is made of protons, neutrons and electrons.",
                          source_ids=["A"])]
    scenes = [Scene(id="s01", narration="Which planet is the biggest?"),
              Scene(id="s02", narration="Jupiter is 142,984 km wide, Saturn 120,536 km and "
                    "Earth 12,742 km.", claim_ids=["C1"]),
              Scene(id="s03", narration="Every atom is made of protons, neutrons and electrons.",
                    claim_ids=["C2"]),
              Scene(id="s04", narration="So Jupiter wins by far.")]
    return Script(title="Biggest planet", hook="h", scenes=scenes, claims=claims)


def _evidence(c1: str, c2: str) -> dict:
    return {"claims": [{"claim_id": "C1", "status": c1, "supported_by": ["A", "B"],
                        "sites": ["nasa.gov", "esa.int"]},
                       {"claim_id": "C2", "status": c2, "supported_by": ["A"],
                        "sites": ["cern.ch"]}]}


def test_only_verified_claims_drive_data_scenes():
    sc = _script()
    vd = V.build(sc, _evidence("verified", "single_source"), "WHAT")
    assert set(vd["scenes"]) == {"s02"} and vd["skipped_unverified"] == ["C2"]
    assert vd["scenes"]["s02"]["sites"] == ["nasa.gov", "esa.int"]
    plan = plan_scenes(sc, "short", "WHAT", "Which planet is the biggest?",
                       data=vd["scenes"])
    types = [s.type for s in plan.scenes]
    assert types[1] == "BarChart" and types[2] != "ScientificDiagram"
    assert plan.scenes[1].claim_ids == ["C1"]
    # no evidence (missing or stale) → no data scenes at all
    assert V.build(sc, None, "WHAT")["scenes"] == {}
    vd = V.build(sc, _evidence("verified", "primary"), "WHAT")
    assert vd["scenes"]["s03"]["type"] == "ScientificDiagram"


def test_pipeline_uses_current_evidence_only(pipeline, tmp_path, monkeypatch):
    import json

    from faceless_studio.util import write_json
    pl = pipeline
    j = pl.studio.create_job("Which planet is the biggest?",
                             calendar_ref={"extra": {"W": "WHAT"}}).id
    pl.set_job_options(j)
    write_json(pl.paths(j).root / "options.json", {"visuals": "animated", "format": "why"})
    good = "Jupiter is 142,984 km wide, Saturn 120,536 km and Earth 12,742 km."
    write_json(pl.paths(j).research, {"topic": "t", "sources": [
        {"id": "A", "url": "https://a.edu/x", "title": "A", "excerpt": good},
        {"id": "B", "url": "https://b.gov/x", "title": "B", "excerpt": good}]})
    write_json(pl.paths(j).script, _script().model_dump())
    monkeypatch.setattr(pl.s.research, "full_text_evidence", False)
    pl.evidence(j)
    assert "C1" in pl.verified_claim_ids(j)
    h1 = pl.assets_input_hash(j)
    pl._animated_assets(j)
    plan = json.loads((pl.paths(j).root / "scene_plan.json").read_text())
    assert plan["scenes"][1]["type"] == "BarChart"
    assert json.loads((pl.paths(j).root / "visual_data.json").read_text())["scenes"]["s02"]
    # the research changes → the evidence is stale → no verified claims, assets stale
    write_json(pl.paths(j).research, {"topic": "t", "sources": []})
    assert pl.verified_claim_ids(j) == [] and pl.assets_input_hash(j) != h1


def test_labels_after_the_figures():
    kind, p = V.data_scene("By mole fraction, dry air contains 78.08% nitrogen, 20.95% "
                           "oxygen, 0.93% argon, 0.04% carbon dioxide, and small amounts of "
                           "other trace gases.", S, "WHAT")
    assert kind == "PieChart"
    assert [x["label"] for x in p["slices"]] == ["Nitrogen", "Oxygen", "Argon",
                                                  "Carbon dioxide"]
    assert [x["value"] for x in p["slices"]] == [78.08, 20.95, 0.93, 0.04]
    assert len(p["title"]) >= 20


def test_unlinked_scene_gets_the_claim_whose_figures_it_states():
    claim = "Dry air contains 78.08% nitrogen, 20.95% oxygen, and 0.93% argon by mole fraction."
    sc = Script(title="Air", hook="h", claims=[ScriptClaim(id="3", text=claim)], scenes=[
        Scene(id="s01", narration="What is air made of?"),
        Scene(id="s02", narration="By mole fraction, dry air contains 78.08% nitrogen, 20.95% "
                                  "oxygen, and 0.93% argon."),
        Scene(id="s03", narration="Only 0.93% is argon, but 78.08% is nitrogen."),  # partial
        Scene(id="s04", narration="That is the mix we breathe.")])
    ev = {"claims": [{"claim_id": "3", "status": "verified", "supported_by": ["A", "B"],
                      "sites": ["a.edu", "b.gov"]}]}
    vd = V.build(sc, ev, "WHAT")
    assert vd["scenes"]["s02"]["type"] == "PieChart" and "s03" not in vd["scenes"]
    assert vd["scenes"]["s02"]["linked"].startswith("figures")
    plan = plan_scenes(sc, "short", "WHAT", "What is air made of?", data=vd["scenes"])
    assert plan.scenes[1].type == "PieChart" and plan.scenes[1].claim_ids == ["3"]
