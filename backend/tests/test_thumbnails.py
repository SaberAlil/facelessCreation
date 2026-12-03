"""5WKnow thumbnails (§17): headline rules, layout fit, contrast, candidates, real renders."""

from __future__ import annotations

import pytest

from faceless_studio import remotion
from faceless_studio import thumbnails as th
from faceless_studio.schemas import Scene, Script, ScriptClaim

SCRIPT = Script(title="Who Invented the Modern Shopping Mall?", hook="h", scenes=[
    Scene(id="s01", narration="Victor Gruen designed Southdale Center, the first enclosed "
                              "shopping mall, which opened in 1956.")],
    claims=[ScriptClaim(id="C1", text="Southdale Center opened in 1956.")])
Q = "Who invented the modern shopping mall?"


@pytest.mark.parametrize("text,problem", [
    ("Meet Victor Gruen", None),
    ("Who Invented Modern Mall?", "repeats the title"),
    ("Shocking Mall Secret", "clickbait"),
    ("Mall Truth Revealed", "'revealed' is not in the script"),
    ("Opened In 1962", "number 1962 is not in the script"),
    ("Gruen", "1 words"),
    ("Southdale Center Explained", "a label, not a hook"),
    ("The First Shopping Mall Ever", "5 words"),
    ("Five Questions. Five Answers. Every Day.", "words (2-4)"),
])
def test_headline_rules(text, problem):
    probs = th.check_headline(text, SCRIPT, Q, SCRIPT.title)
    assert (not probs) if problem is None else any(problem in p for p in probs), probs


def test_fallback_headline():
    assert th.fallback_headline("Victor Gruen", "WHO", Q) == ("Meet Victor Gruen", ["Gruen"])
    text, _ = th.fallback_headline("Black Friday (shopping)", "WHERE", "Where…?")
    assert text == "But Where?"
    assert th.fallback_headline("the spacing effect", "WHEN", "When…?")[0] == "When, Exactly?"


def test_hooks_are_short_figures_and_questions_first():
    sc = Script(title="Rainforests", hook="h", scenes=[
        Scene(id="s1", narration="One hectare holds 42,000 different insect species, 807 trees "
                                 "of 313 distinct species and 1,500 types of plants since 2011."),
        Scene(id="s2", narration="They are the world's largest pharmacy.")])
    hooks = [t for t, _ in th.number_hooks(sc)]
    assert hooks[0] == "42,000 Insect Species" and "807 Trees" in hooks
    assert not any("2011" in h or "Types" in h for h in hooks)
    for good, bad in (("42,000 Insect Species", "Life Density"), ("Hidden Pharmacy?", "But Why?"),
                      ("Too Cheap?", "Pricing Strategy")):
        assert th.hook_score(good, "Rainforests") > th.hook_score(bad, "Rainforests")


def test_gruen_case_always_gets_a_valid_headline():
    sc = Script(title="What Is the Gruen Transfer?", hook="h", scenes=[
        Scene(id="s01", narration="The Gruen transfer is the moment shoppers lose track of "
                                  "their plans in a mall designed to distract them.")])
    q = "What is the Gruen transfer, and how do shopping malls use it?"
    ok = lambda x: not th.check_headline(x, sc, q, sc.title,  # noqa: E731
                                         context="Gruen transfer Consumer psychology")
    assert ok("Gruen Transfer Explained") is False and ok("Mall Psychology Trick")
    assert ok("Why Malls Confuse You") is False  # 'confuse' is not in the script
    assert any(ok(x) for x, _ in th.fallback_headlines("Gruen transfer", "WHAT", q))


def test_fit_and_contrast():
    size, fits = th.fit_size("FIRST TRUE MODERN MALL", *th.headline_box((3840, 2160), 1))
    assert fits and size >= 200
    size, fits = th.fit_size("A " + "X" * 60, *th.headline_box((3840, 2160), 3))
    assert not fits  # a word too long for the box is reported, not clipped silently
    assert th.contrast(th.YELLOW, th.PURPLE) >= 4.5 and th.contrast(th.WHITE, th.NAVY) > 12


def test_candidates_vary_templates_and_keep_the_best_hero_large():
    hs = {"question": {"kind": "question"}, "icon": {"kind": "icon", "icon": "mall"},
          "monogram": {"kind": "monogram", "initials": "VG", "name": "Victor Gruen"}}
    picks = th.candidates(hs, "WHO", [])
    assert [t for t, _ in picks] == [1, 2, 3]
    assert picks[0][1]["kind"] == "icon" and picks[1][1]["kind"] == "monogram"
    recent = [{"template": 1}, {"template": 1}, {"template": 2}]
    assert th.candidates(hs, "WHO", recent)[0][0] in (3, 5)  # least recently used first
    for cat in ("WHO", "WHAT", "WHERE", "WHEN", "WHY"):
        assert th.candidates(hs, cat, [])  # every category has preferences


@pytest.mark.skipif(not remotion.available(
    __import__("faceless_studio.config").config.get_settings())[0],
    reason="Remotion not installed (cd video && npm ci)")
def test_every_template_renders_in_both_orientations(settings, tmp_path):
    import cv2
    heroes = {1: {"kind": "icon", "icon": "mall"}, 2: {"kind": "map", "highlights": ["Italy"],
                                                       "focus": "Italy"},
              3: {"kind": "icon", "icon": "globe"},
              4: {"kind": "split", "left": {"label": "Myth"}, "right": {"label": "Fact"}},
              5: {"kind": "number", "value": "1956", "label": "opening year"}}
    jobs = []
    for t, hero in heroes.items():
        for w, h in ((3840, 2160), (2160, 3840)):
            jobs.append({"composition": "Thumbnail", "frame": 0, "scale": 0.25,
                         "out": str(tmp_path / f"t{t}-{w}.png"),
                         "plan": {"width": w, "height": h, "template": t, "category": "WHERE",
                                  "headline": "Meet Victor Gruen", "highlight": ["Gruen"],
                                  "logo": None, "hero": hero}})
    lines = remotion.render_stills(settings, jobs, tmp_path, tmp_path / "work")
    assert not [ln for ln in lines if ln.startswith("FAIL")], lines
    for t in heroes:
        for w, h in ((3840, 2160), (2160, 3840)):
            img = cv2.imread(str(tmp_path / f"t{t}-{w}.png"))
            assert img.shape[:2] == (h // 4, w // 4)
            # bottom-right corner (YouTube's duration overlay) holds no headline text
            corner = img[int(img.shape[0] * 0.88):, int(img.shape[1] * 0.8):]
            assert (corner > 245).all(axis=2).mean() < 0.02, f"template {t} {w}"
