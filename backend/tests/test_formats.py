"""Video formats: why / ranked countdown / facts list, and their on-screen badges."""

from __future__ import annotations

from faceless_studio import remotion
from faceless_studio.formats import paragraph_badges
from faceless_studio.providers.llm import build_messages
from faceless_studio.schemas import Research, SceneAsset


def test_badges_from_paragraphs():
    paras = ["Five store tricks, ranked by how much they cost you.",
             "Number five: free samples.", "Number four: music.", "#3 the layout.",
             "Number two: loyalty cards.", "Number one: the .99 price.", "Now you know."]
    assert paragraph_badges(paras, "ranked") == ["", "#5", "#4", "#3", "#2", "#1", ""]
    facts = ["Hook.", "Fact one: receipts fade.", "Fact 2: ink is heat-sensitive.", "End."]
    assert paragraph_badges(facts, "facts") == ["", "FACT 1", "FACT 2", ""]
    assert paragraph_badges(paras, "why") == [""] * 7


def test_prompt_asks_for_the_format():
    r = Research(topic="t")
    ranked = build_messages("Store tricks", r, "Ch", 135, 165, "ranked")
    assert "Number five:" in ranked[0]["content"]
    assert "Fact one:" in build_messages("Receipts", r, "Ch", 135, 165, "facts")[0]["content"]
    assert "FORMAT:" not in build_messages("Why x", r, "Ch", 135, 165)[0]["content"]


def test_badge_spans_in_plan(settings):
    a = SceneAsset(scene_id="s", kind="image", path="x", sha256="0", license="l",
                   commercial_use=True, provider="upload")
    scenes = [(a, "m.jpg", 3000, 4000, i) for i in range(4)]
    plan = remotion.build_plan(settings, scenes, [30, 30, 30, 30], 120, [],
                               [[(30, None)]] * 4, [0] * 4, None, ["", "#5", "#5", "#4"])
    assert plan["badges"] == [{"text": "#5", "from": 30, "to": 90},
                              {"text": "#4", "from": 90, "to": 120}]


def test_written_ranked_script_gets_badges(pipeline, research_file, tmp_path):
    script = tmp_path / "ranked.md"
    script.write_text("# Five pricing tricks\nHook: Five tricks, ranked.\n\n"
                      "Five pricing tricks, ranked by how often you meet them.\n\n"
                      "Number five: bundles hide the unit price.\n\n"
                      "Number four: the decoy option makes the middle one look cheap.\n\n"
                      "Now you know.\n", encoding="utf-8")
    j = pipeline.studio.create_job("Ranking pricing tricks").id
    pipeline.set_job_options(j, fmt="ranked")
    pipeline.draft(j, script_file=script, research_file=research_file)
    assert [s.badge for s in pipeline.script(j).scenes] == ["", "#5", "#4", ""]


def test_links_with_brackets_are_kept():
    from faceless_studio.research import parse_research_cell
    links, _ = parse_research_cell("https://en.wikipedia.org/wiki/Black_Friday_(shopping)\n"
                                   "(see https://example.org/a)")
    assert [u for u, _ in links] == ["https://en.wikipedia.org/wiki/Black_Friday_(shopping)",
                                     "https://example.org/a"]


def test_items_run_together_are_split():
    from faceless_studio.formats import split_items
    paras = ["Hook.", "Fact one: A. Fact two: B. Fact three: C.", "End."]
    items = split_items(paras, "facts")
    assert items == ["Hook.", "Fact one: A.", "Fact two: B.", "Fact three: C.", "End."]
    assert paragraph_badges(items, "facts")[1:4] == ["FACT 1", "FACT 2", "FACT 3"]
    assert split_items(paras, "why") == paras
