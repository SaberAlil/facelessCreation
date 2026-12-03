"""5WKnow Stage D: the 25 scene types — prop schemas, planner rules, and a real still
render of every type in 9:16 and 16:9 (skipped without the Remotion project)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from faceless_studio import remotion
from faceless_studio.emoji_icons import EMOJI
from faceless_studio.scene_plan import (
    _ICONS,
    _SETTINGS,
    ICONS,
    REGISTRY,
    _special,
    country_name,
    icons_in,
    plan_scenes,
)
from faceless_studio.schemas import Scene, Script

SAMPLES: dict[str, dict] = {
    "QuestionReveal": {"question": "Who helped establish our understanding of black holes?",
                       "category": "WHO"},
    "FactCard": {"text": "Light cannot escape the event horizon.", "label": "WHO",
                 "style": "card"},
    "BigNumber": {"value": "4.3", "label": "million times the mass of the Sun"},
    "Timeline": {"events": [{"year": "1916", "label": "Schwarzschild's solution"},
                            {"year": "1967", "label": "Wheeler names black holes"},
                            {"year": "2019", "label": "First image"}]},
    "AnswerReveal": {"answer": "Many scientists, over a century of work.", "category": "WHO"},
    "BrandOutro": {"brand": "5WKnow", "slogan": "Five Questions. Five Answers. Every Day."},
    "Counter": {"value": "26,000", "unit": "light-years", "label": "from Earth"},
    "Ranking": {"metric": "Largest planets by diameter", "scope": "Solar System",
                "items": [{"rank": 1, "label": "Jupiter", "value": "139,820 km"},
                          {"rank": 2, "label": "Saturn", "value": "116,460 km"},
                          {"rank": 3, "label": "Uranus", "value": "50,724 km"}]},
    "BarChart": {"title": "Planet diameters", "unit": "km", "source_note": "NASA fact sheet",
                 "items": [{"label": "Earth", "value": 12756}, {"label": "Mars", "value": 6792},
                           {"label": "Venus", "value": 12104}]},
    "LineChart": {"title": "Known exoplanets", "source_note": "NASA Exoplanet Archive",
                  "points": [{"label": "2000", "value": 50}, {"label": "2010", "value": 500},
                             {"label": "2020", "value": 4300}]},
    "PieChart": {"title": "Universe content", "unit": "%", "source_note": "Planck 2018",
                 "slices": [{"label": "Dark energy", "value": 68},
                            {"label": "Dark matter", "value": 27},
                            {"label": "Ordinary matter", "value": 5}]},
    "WorldMap": {"highlights": ["Chile", "USA"], "label": "Telescopes that joined the image"},
    "MapZoom": {"country": "Italy", "label": "Where it happened"},
    "SizeComparison": {"a": {"label": "Earth", "value": 12756},
                       "b": {"label": "Moon", "value": 3474}, "unit": "km", "to_scale": True},
    "DistanceComparison": {"a": {"label": "To the Moon", "value": 384400},
                           "b": {"label": "To the Sun", "value": 149600000}, "unit": "km",
                           "to_scale": False},
    "SplitScreen": {"left": {"title": "SUN", "text": "Becomes a white dwarf"},
                    "right": {"title": "MASSIVE STARS", "text": "Can collapse into black holes"}},
    "MythVsFact": {"myth": "Black holes suck everything in",
                   "fact": "From far away they pull like any star of the same mass"},
    "ProcessFlow": {"steps": ["Star runs out of fuel", "Core collapses", "Black hole forms"]},
    "ScientificDiagram": {"title": "Parts of an atom", "shape": "atom",
                          "parts": [{"label": "Nucleus"}, {"label": "Electrons"}]},
    "CrossSection": {"title": "Inside the Earth", "to_scale": True,
                     "layers": [{"label": "Crust", "thickness": 35},
                                {"label": "Mantle", "thickness": 2850},
                                {"label": "Outer core", "thickness": 2200},
                                {"label": "Inner core", "thickness": 1220}]},
    "ObjectAnimation": {"icon": "telescope", "caption": "Telescopes changed what we could see."},
    "ObjectRow": {"items": [{"icon": "butterfly", "label": "insects"},
                            {"icon": "bird", "label": "birds"}], "caption": "Insects and birds."},
    "SceneryAnimation": {"setting": "forest", "caption": "A rainforest.", "rain": True},
    "OrbitAnimation": {"center": "Sun", "bodies": [{"label": "Earth", "period": 1},
                                                    {"label": "Mars", "period": 1.88}]},
    "QuoteCard": {"quote": "The most incomprehensible thing about the world is that it is "
                           "comprehensible.", "attribution": "Einstein"},
    "PortraitCard": {"name": "Karl Schwarzschild", "role": "Astronomer", "years": "1873–1916"},
    "ImageReveal": {"src": "media/test-photo.png", "credit": "Test pattern, CC0",
                    "caption": "A licensed photo"},
}


def test_registry_has_all_27_types_and_samples_validate():
    assert len(REGISTRY) == 27 and set(SAMPLES) == set(REGISTRY)
    for kind, props in SAMPLES.items():
        REGISTRY[kind].model_validate(props)


@pytest.mark.parametrize("kind,props", [
    ("BarChart", {"title": "x y z", "items": [{"label": "a", "value": 1}]}),  # no source
    ("Ranking", {"metric": "Biggest", "items": [{"rank": 1, "label": "x"}]}),  # one item
    ("WorldMap", {"highlights": ["Atlantis"]}),
    ("PieChart", {"title": "abc", "source_note": "src",
                  "slices": [{"label": "a", "value": 0}, {"label": "b", "value": 0}]}),
    ("ImageReveal", {"src": "https://example.org/x.jpg", "credit": "someone"}),
    ("ObjectAnimation", {"icon": "unicorn", "caption": "nope nope"}),
    ("ObjectRow", {"items": [{"icon": "bird", "label": "birds"}], "caption": "one only"}),
    ("SceneryAnimation", {"setting": "hell", "caption": "nope nope"}),
])
def test_bad_props_are_rejected(kind, props):
    with pytest.raises(ValueError):
        REGISTRY[kind].model_validate(props)


def test_country_aliases():
    assert country_name("USA") == "United States of America"
    assert country_name("Italy") == "Italy" and country_name("Narnia") is None


class _S:
    def __init__(self, text: str):
        self.narration = text


def test_planner_patterns_are_verbatim():
    myth = _special(_S("Many people think black holes suck everything in. In fact, from far "
                       "away they pull like any other star."), "WHO")
    assert myth == ("MythVsFact", {"myth": "black holes suck everything in",
                                   "fact": "from far away they pull like any other star"})
    q = _special(_S('Einstein wrote, "The most incomprehensible thing about the world is that '
                    'it is comprehensible."'), "WHO")
    assert q[0] == "QuoteCard" and q[1]["attribution"] == "Einstein"
    steps = _special(_S("First the star runs out of fuel, then its core collapses, and finally "
                        "a black hole forms."), "WHY")
    assert steps == ("ProcessFlow", {"steps": ["the star runs out of fuel", "its core collapses",
                                               "a black hole forms"]})
    assert _special(_S("The data came from Chile."), "WHERE")[0] == "MapZoom"
    assert _special(_S("The data came from Chile."), "WHO") is None  # one country, not WHERE


def test_planner_variety_and_ranking():
    texts = ["Ranking question?", "Number five is Mars.", "Number four is Venus.",
             "Number three is Uranus.", "It sits 384,400 km away from us.", "A plain sentence.",
             "Another plain sentence.", "A third plain sentence.", "Number one is Jupiter.",
             "So that is the list."]
    badges = ["", "#5", "#4", "#3", "", "", "", "", "#1", ""]
    sc = Script(title="Ranking 5 planets by size", hook="h", scenes=[
        Scene(id=f"s{i:02d}", narration=t, badge=b)
        for i, (t, b) in enumerate(zip(texts, badges, strict=True), 1)])
    plan = plan_scenes(sc, "short", "WHAT", "Which planets are biggest?")
    types = [s.type for s in plan.scenes]
    assert "Ranking" in types and types[4] == "Counter"
    rank = next(s for s in plan.scenes if s.type == "Ranking").props
    assert [i["rank"] for i in rank["items"]] == [5, 4, 3, 1]
    styles = [s.props.get("style") for s in plan.scenes if s.type == "FactCard"]
    assert len(set(styles)) > 1  # neighbouring cards use different layouts
    assert all(types[i] != types[i + 1] or types[i] == "FactCard" for i in range(len(types) - 1))


@pytest.mark.skipif(not remotion.available(
    __import__("faceless_studio.config").config.get_settings())[0],
    reason="Remotion not installed (cd video && npm ci)")
def test_every_scene_type_renders_in_both_formats(settings, tmp_path):
    import cv2

    from faceless_studio.util import run
    public = tmp_path / "public"
    (public / "media").mkdir(parents=True)
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720",
         "-frames:v", "1", str(public / "media" / "test-photo.png")], timeout=30)
    jobs = []
    for w, h in ((1080, 1920), (1920, 1080)):
        blank = {"type": "None", "props": {}}  # backdrop only: what "drew nothing" looks like
        jobs.append({"plan": remotion.scene_still_plan(blank, w, h), "frame": 60, "scale": 0.25,
                     "out": str(tmp_path / f"blank-{w}.png")})
        for kind, props in SAMPLES.items():
            if kind == "BrandOutro":
                plan = remotion.scene_still_plan(blank, w, h, outro={**props, "logo": None})
            else:
                valid = REGISTRY[kind].model_validate(props).model_dump()  # as in real plans
                plan = remotion.scene_still_plan({"type": kind, "props": valid}, w, h)
            jobs.append({"plan": plan, "frame": 60 if kind != "BrandOutro" else 80,
                         "scale": 0.25, "out": str(tmp_path / f"{kind}-{w}.png")})
    lines = remotion.render_stills(settings, jobs, public, tmp_path / "work")
    failed = [ln for ln in lines if ln.startswith("FAIL")]
    assert not failed, failed
    for w in (1080, 1920):
        blank = cv2.imread(str(tmp_path / f"blank-{w}.png")).astype(float)
        for kind in SAMPLES:
            img = cv2.imread(str(tmp_path / f"{kind}-{w}.png")).astype(float)
            assert img.shape == blank.shape, kind
            # an empty frame scores ~0; sparse line drawings score from ~1.5
            assert abs(img - blank).mean() > 1.0, f"{kind} at {w} drew nothing"


def test_every_icon_is_drawn():
    """The planner can only name drawings that exist in the video project (and all of them)."""
    src = (Path(__file__).parents[2] / "video/src/objects.tsx").read_text()
    drawn = set(re.findall(r"\w+", src[src.index("export const ICON"):].split("{", 1)[1]))
    emoji = json.loads((Path(__file__).parents[2] / "video/src/emoji.json").read_text())
    assert set(emoji) == set(EMOJI) and all(x.startswith("<") for x in emoji.values())
    drawn = drawn - {"FLUENT"} | set(emoji)
    assert set(ICONS) == drawn and {n for n, _rx in _ICONS} <= drawn
    scenery = (Path(__file__).parents[2] / "video/src/scenery.tsx").read_text()
    assert all(f"{n}:" in scenery for n, _rx in _SETTINGS)


def test_drawings_follow_whole_words():
    def icons(t):
        return [n for n, _w in icons_in(t)]
    assert icons("Streetlights are never private.") == []             # "street" is not "tree"
    assert icons("unique insects and birds") == ["butterfly", "bird"]
    assert icons_in("Warmth and heavy rainfall.")[1] == ("rain", "rainfall")  # its own word
    assert icons("the planet’s lungs") == ["globe"] and icons("many planets") == ["planet"]
    assert "apple" not in icons("Apple sold the Macintosh") + icons("food webs")
    assert "ball" not in icons("a small team of engineers")
    assert "mall" not in icons("The forest stores carbon.")
    assert "rocket" not in icons("The product was launched.")


def test_planner_uses_landscapes_groups_and_never_repeats_a_drawing():
    lines = ["Why are rainforests important?", "Rainforests are dense and old.",
             "They host unique insects and birds.", "Trees grow tall there.",
             "Trees grow old there.", "Trees fall there too.", "And that is the answer."]
    sc = Script(title="Rainforests", hook="h", scenes=[
        Scene(id=f"s{i}", narration=t) for i, t in enumerate(lines, 1)])
    plan = plan_scenes(sc, "short", "WHY", "Why are rainforests important?")
    types = [s.type for s in plan.scenes]
    assert types[1] == "SceneryAnimation" and types[2] == "ObjectRow"
    assert types[3:6] == ["ObjectAnimation", "FactCard", "FactCard"]  # one tree is enough
    labels = [i["label"] for i in plan.scenes[2].props["items"]]
    assert labels == ["insects", "birds"]
