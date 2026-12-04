"""Scene plan (schema v1) and the deterministic scene planner for animated videos.

A scene plan maps every narration scene of an approved script to one registered scene
type with strictly validated props. Remotion draws each type (video/src/scenes.tsx) in
both 9:16 and 16:9. All on-screen text is taken verbatim from the approved narration or
the topic question, so visuals never add unchecked facts. No model calls: the plan is
reproducible. Planned times come from the script estimate; measured frames are filled in
from the real narration timing (``with_timing``) and drive chapters.
"""

from __future__ import annotations

import re
from typing import Annotated, Literal, get_args

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from .emoji_icons import EMOJI
from .schemas import Script, VoiceTiming
from .util import ValidationFailed

SCHEMA_VERSION = 1
CATEGORY = Literal["WHO", "WHAT", "WHERE", "WHEN", "WHY"]


class _Props(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QuestionRevealProps(_Props):
    question: str = Field(min_length=5, max_length=160)
    category: CATEGORY
    hook: str = Field(default="", max_length=100)  # the video's title, big, first
    icons: list[Icon] = Field(default_factory=list, max_length=3)  # drawn around the hook
    # the video's first photo behind the hook, so the first frame is a real picture
    photo: str = Field(default="", max_length=200)
    credit: str = Field(default="", max_length=140)


class FactCardProps(_Props):
    text: str = Field(min_length=3, max_length=140)
    label: str = Field(default="", max_length=24)
    # layouts alternate for variety
    style: Literal["card", "bold", "quote", "marker", "lines"] = "card"


class BigNumberProps(_Props):
    value: str = Field(min_length=1, max_length=14)
    label: str = Field(default="", max_length=70)


class TimelineEvent(_Props):
    year: str = Field(pattern=r"^\d{1,4}( BCE| BC| CE| AD)?$")
    label: str = Field(min_length=1, max_length=48)


class TimelineProps(_Props):
    events: list[TimelineEvent] = Field(min_length=2, max_length=6)


class AnswerRevealProps(_Props):
    answer: str = Field(min_length=3, max_length=160)
    category: CATEGORY


class BrandOutroProps(_Props):
    brand: str = Field(max_length=24)
    slogan: str = Field(max_length=60)


class CounterProps(_Props):
    value: str = Field(pattern=r"^\d{1,3}(,\d{3})*(\.\d+)?$|^\d+(\.\d+)?$")
    unit: str = Field(min_length=1, max_length=30)
    label: str = Field(default="", max_length=70)


class RankItem(_Props):
    rank: int = Field(ge=1, le=20)
    label: str = Field(min_length=1, max_length=50)
    value: str = Field(default="", max_length=20)


class RankingProps(_Props):
    metric: str = Field(min_length=3, max_length=70)  # what is ranked, by what
    scope: str = Field(default="", max_length=60)     # geography / date / population
    items: list[RankItem] = Field(min_length=2, max_length=10)


class DataPoint(_Props):
    label: str = Field(min_length=1, max_length=30)
    value: float


class _ChartProps(_Props):
    title: str = Field(min_length=3, max_length=70)
    unit: str = Field(default="", max_length=20)
    source_note: str = Field(min_length=3, max_length=90)  # where the numbers come from


class BarChartProps(_ChartProps):
    items: list[DataPoint] = Field(min_length=2, max_length=8)


class LineChartProps(_ChartProps):
    points: list[DataPoint] = Field(min_length=2, max_length=20)


class PieChartProps(_ChartProps):
    slices: list[DataPoint] = Field(min_length=2, max_length=6)

    @field_validator("slices")
    @classmethod
    def _positive(cls, v: list[DataPoint]) -> list[DataPoint]:
        if any(s.value < 0 for s in v) or sum(s.value for s in v) <= 0:
            raise ValueError("pie slices must be non-negative with a positive total")
        return v


def _country_data() -> dict:
    import json
    from pathlib import Path
    return json.loads((Path(__file__).parent / "data" / "countries.json").read_text())


def country_name(name: str) -> str | None:
    """The Natural Earth name for a country name or alias (None = not on the map)."""
    d = _country_data()
    if name in d["names"]:
        return name
    return d["aliases"].get(name)


class WorldMapProps(_Props):
    highlights: list[str] = Field(min_length=1, max_length=8)
    label: str = Field(default="", max_length=70)

    @field_validator("highlights")
    @classmethod
    def _known(cls, v: list[str]) -> list[str]:
        out = []
        for n in v:
            c = country_name(n)
            if c is None:
                raise ValueError(f"{n!r} is not a country on the map data")
            out.append(c)
        return list(dict.fromkeys(out))


class MapZoomProps(_Props):
    country: str
    label: str = Field(default="", max_length=70)

    @field_validator("country")
    @classmethod
    def _known(cls, v: str) -> str:
        c = country_name(v)
        if c is None:
            raise ValueError(f"{v!r} is not a country on the map data")
        return c


class Measured(_Props):
    label: str = Field(min_length=1, max_length=40)
    value: float = Field(gt=0)


class SizeComparisonProps(_Props):
    a: Measured
    b: Measured
    unit: str = Field(min_length=1, max_length=20)
    to_scale: bool = True  # False → the scene says "not to scale"


class DistanceComparisonProps(SizeComparisonProps):
    pass


class Side(_Props):
    title: str = Field(default="", max_length=30)
    text: str = Field(min_length=3, max_length=120)


class SplitScreenProps(_Props):
    left: Side
    right: Side


class MythVsFactProps(_Props):
    myth: str = Field(min_length=5, max_length=150)
    fact: str = Field(min_length=5, max_length=150)


class ProcessFlowProps(_Props):
    steps: list[str] = Field(min_length=2, max_length=6)

    @field_validator("steps")
    @classmethod
    def _short(cls, v: list[str]) -> list[str]:
        if any(not 2 <= len(s) <= 60 for s in v):
            raise ValueError("each step must be 2-60 characters")
        return v


class Labelled(_Props):
    label: str = Field(min_length=1, max_length=34)


class ScientificDiagramProps(_Props):
    title: str = Field(min_length=3, max_length=60)
    shape: Literal["atom", "cell", "layers", "cycle"]
    parts: list[Labelled] = Field(min_length=2, max_length=6)
    note: str = "Simplified diagram"


class Layer(_Props):
    label: str = Field(min_length=1, max_length=34)
    thickness: float = Field(gt=0)


class CrossSectionProps(_Props):
    title: str = Field(min_length=3, max_length=60)
    layers: list[Layer] = Field(min_length=2, max_length=7)
    to_scale: bool = False


# drawings of video/src/objects.tsx, then those of emoji_icons.py (video/src/emoji.json)
_Drawn = Literal["globe", "lightbulb", "atom", "book", "rocket", "clock", "coin", "gear", "leaf",
               "magnifier", "telescope", "mall", "bag", "tree", "rain", "sun", "mountain", "wave",
               "mushroom", "fish", "bird", "butterfly", "people", "brain", "heart", "pill",
               "flask", "microscope", "dna", "computer", "phone", "train", "ship", "plane",
               "factory", "bolt", "temple", "crown", "scroll", "speech", "music", "palette",
               "ruler", "ball", "medal", "wheat", "apple", "planet", "star"]
ICONS = (*get_args(_Drawn), *EMOJI)


def _known(v: str) -> str:
    if v not in ICONS:
        raise ValueError(f"unknown drawing {v!r}")
    return v


Icon = Annotated[str, AfterValidator(_known)]


class ObjectAnimationProps(_Props):
    icon: Icon
    caption: str = Field(min_length=3, max_length=120)


class ObjectItem(_Props):
    icon: Icon
    label: str = Field(min_length=2, max_length=20)  # the narration's own word


class ObjectRowProps(_Props):
    items: list[ObjectItem] = Field(min_length=2, max_length=3)
    caption: str = Field(min_length=3, max_length=120)


class SceneryAnimationProps(_Props):
    setting: Literal["forest", "space", "ocean", "city", "mountains", "desert", "farm"]
    caption: str = Field(min_length=3, max_length=120)
    rain: bool = False


class Orbiter(_Props):
    label: str = Field(min_length=1, max_length=24)
    period: float = Field(gt=0)  # relative orbital period (drives speed only)


class OrbitAnimationProps(_Props):
    center: str = Field(min_length=1, max_length=24)
    bodies: list[Orbiter] = Field(min_length=1, max_length=5)
    to_scale: bool = False


class QuoteCardProps(_Props):
    quote: str = Field(min_length=10, max_length=220)
    attribution: str = Field(min_length=2, max_length=60)


class PortraitCardProps(_Props):
    """A name card for a real person. Never a generated or invented face: no image field;
    a licensed photo goes through ImageReveal with its credit."""
    name: str = Field(min_length=2, max_length=60)
    role: str = Field(default="", max_length=80)
    years: str = Field(default="",
                       pattern=r"^$|^\d{1,4}( BCE| BC)?\s*[–-]\s*(\d{1,4}( BCE| BC)?)?$")


class ImageRevealProps(_Props):
    src: str = Field(pattern=r"^media/[A-Za-z0-9._-]+$")  # a licensed file in the job
    credit: str = Field(min_length=3, max_length=140)    # creator + licence, required
    caption: str = Field(default="", max_length=100)  # label: what the file says it shows
    # card: bordered picture; full: fills the frame, slow zoom; print: framed print (small
    # or upright pictures are never stretched)
    layout: Literal["card", "full", "print"] = "card"
    width: int = Field(default=0, ge=0)
    height: int = Field(default=0, ge=0)
    highlight: list[float] | None = None  # [x, y] 0..1 in the photo, placed by the owner

    @field_validator("highlight")
    @classmethod
    def _inside(cls, v: list[float] | None) -> list[float] | None:
        if v is not None and (len(v) != 2 or any(not 0 <= x <= 1 for x in v)):
            raise ValueError("highlight is [x, y] inside the photo (0..1)")
        return v


# Allowlisted scene registry: type → props model (25 types)
REGISTRY: dict[str, type[_Props]] = {
    "QuestionReveal": QuestionRevealProps, "FactCard": FactCardProps,
    "BigNumber": BigNumberProps, "Timeline": TimelineProps,
    "AnswerReveal": AnswerRevealProps, "BrandOutro": BrandOutroProps,
    "Counter": CounterProps, "Ranking": RankingProps, "BarChart": BarChartProps,
    "LineChart": LineChartProps, "PieChart": PieChartProps, "WorldMap": WorldMapProps,
    "MapZoom": MapZoomProps, "SizeComparison": SizeComparisonProps,
    "DistanceComparison": DistanceComparisonProps, "SplitScreen": SplitScreenProps,
    "MythVsFact": MythVsFactProps, "ProcessFlow": ProcessFlowProps,
    "ScientificDiagram": ScientificDiagramProps, "CrossSection": CrossSectionProps,
    "ObjectAnimation": ObjectAnimationProps, "ObjectRow": ObjectRowProps,
    "SceneryAnimation": SceneryAnimationProps, "OrbitAnimation": OrbitAnimationProps,
    "QuoteCard": QuoteCardProps, "PortraitCard": PortraitCardProps,
    "ImageReveal": ImageRevealProps,
}


class PlanScene(_Props):
    scene_id: str
    type: str
    props: dict
    claim_ids: list[str] = Field(default_factory=list)
    planned_s: float = Field(ge=0)
    start_frame: int | None = None  # measured (real narration timing)
    end_frame: int | None = None

    @model_validator(mode="after")
    def _props_valid(self) -> PlanScene:
        if self.type not in REGISTRY:
            raise ValueError(f"unknown scene type {self.type!r}")
        self.props = REGISTRY[self.type].model_validate(self.props).model_dump()
        return self


class Chapter(_Props):
    title: str = Field(min_length=1, max_length=80)
    scene_id: str
    start_s: float | None = None  # measured


class Disclosure(_Props):
    synthetic_voice: bool = True
    ai_visuals: bool = False
    reason: str = "Narration is a synthetic (text-to-speech) voice; visuals are original " \
                  "programmatic graphics"


class ScenePlan(_Props):
    schema_version: Literal[1] = 1
    topic_id: str = ""
    date: str = ""
    category: CATEGORY
    title: str
    locale: str = "en"
    format: Literal["short", "long"]
    source_ids: list[str] = Field(default_factory=list)
    claim_ids: list[str] = Field(default_factory=list)
    chapters: list[Chapter] = Field(default_factory=list)
    scenes: list[PlanScene] = Field(min_length=1)
    outro: BrandOutroProps
    disclosure: Disclosure = Field(default_factory=Disclosure)

    @field_validator("scenes")
    @classmethod
    def _unique(cls, v: list[PlanScene]) -> list[PlanScene]:
        ids = [s.scene_id for s in v]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate scene ids")
        return v

    @model_validator(mode="after")
    def _refs_and_frames(self) -> ScenePlan:
        known = set(self.claim_ids)
        ids = {s.scene_id for s in self.scenes}
        for s in self.scenes:
            bad = set(s.claim_ids) - known
            if bad:
                raise ValueError(f"scene {s.scene_id} cites unknown claims {sorted(bad)}")
        for c in self.chapters:
            if c.scene_id not in ids:
                raise ValueError(f"chapter {c.title!r} starts at unknown scene {c.scene_id}")
        last = -1
        for s in self.scenes:
            if s.start_frame is None:
                continue
            if s.end_frame is None or s.start_frame < last or s.end_frame <= s.start_frame:
                raise ValueError(f"scene {s.scene_id}: frames must be ordered and "
                                 "non-overlapping")
            last = s.end_frame
        return self


def validate_plan(data: dict) -> ScenePlan:
    try:
        return ScenePlan.model_validate(data)
    except ValidationError as e:
        raise ValidationFailed(f"invalid scene plan: {e}") from e


# ------------------------------------------------------------------- planner

_YEAR = re.compile(r"\b(1[0-9]{3}|20[0-9]{2})(?:s\b|\b)")  # 1916, or a decade: 1960s
# a number that is not part of a word or an ordinal ("18th", "1st" are skipped)
_NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])(\s?%| percent)?")


def _clip(text: str, max_chars: int) -> str:
    """Verbatim start of ``text`` that fits: whole first sentence/clause if short enough,
    else whole words plus an ellipsis (never cuts inside a word)."""
    text = " ".join(text.split())
    sentence = re.split(r"(?<=[.!?])\s", text)[0]
    if 3 <= len(sentence) <= max_chars:
        return sentence
    clause = re.split(r"[,;:—–]\s", text)[0]
    if len(clause) <= max_chars and len(clause.split()) >= 4:  # not just "For example"
        return clause
    words, out = text.split(), ""
    for w in words:
        if len(out) + len(w) + 2 > max_chars:
            break
        out = f"{out} {w}".strip()
    return f"{out}…" if out else text[:max_chars]


def _number_in(text: str) -> tuple[str, str] | None:
    """(value, label) for a scene that states one notable number (not a year)."""
    for m in _NUMBER.finditer(text):
        raw = m.group(1)
        if _YEAR.fullmatch(raw) or raw in ("1", "2", "3", "4", "5"):
            continue
        if re.match(r"[-–]\w", text[m.end():]) or re.search(r"\w[-–]$", text[:m.start()]):
            continue  # half of "130-year-old" or "40–75 percent"
        value = raw + ("%" if m.group(2) else "")
        after = text[m.end():].strip(" ,.;:")
        return value, _clip(after, 60) if after else ""
    return None


def _words(text: str, n: int) -> str:
    """Whole words of ``text`` up to ``n`` characters (… when cut)."""
    if len(text) <= n:
        return text
    out = ""
    for w in text.split():
        if len(out) + len(w) + 2 > n:
            break
        out = f"{out} {w}".strip()
    return out.rstrip(",;:") + "…"


def _year_events(script: Script) -> list[tuple[str, str, str]]:
    """(scene_id, year, label) — one per sentence that names exactly one year, the label
    being that sentence without its date phrase ("This marketing event began" for "…began
    in 2005."). A sentence with two years ("from $2.65 billion in 2014 to $6.59 billion by
    2017") is skipped: put under one year it would misstate what happened when. The first
    sentence per year wins."""
    out: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for sc in script.scenes:
        for sent in re.split(r"(?<=[.!?])\s+", " ".join(sc.narration.split())):
            years = {m.group(1) for m in _YEAR.finditer(sent)}
            if len(years) != 1:
                continue
            year = years.pop()
            if year in seen:
                continue
            if re.search(rf"\b(before|after|until|till|prior to)\s+(?:the\s+)?{year}", sent,
                         re.I):
                continue  # "Before 2000, …" under 2000 would say the opposite
            label = re.sub(rf"(?i)(?:^|,?\s*)(?:in|on|by|since|from|during|of)?\s*(?:the\s+)?"
                           rf"(?:[A-Z][a-z]+\s+\d{{1,2}},\s*)?{year}s?\b,?", " ", sent)
            label = " ".join(label.split()).strip(" .,;:—–")
            if len(label) < 12:
                label = sent.strip()
            seen.add(year)
            out.append((sc.id, year, _words(label[0].upper() + label[1:], 46)))
    return out


_UNITS = (r"km|kilometres|kilometers|miles|metres|meters|years|light-years|degrees|kg|"
          r"kilograms|tonnes|tons|people|species|times|million|billion|trillion")
_UNIT_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s+(" + _UNITS + r")\b",
                       re.I)
_MYTH = re.compile(r"(?:many people (?:think|believe)|it'?s a (?:common )?myth that|"
                   r"contrary to popular belief,?|a common misconception is that)\s+(.+?)[.;]\s*"
                   r"(?:in fact|actually|in reality|but in reality|the truth is)[, ]+(.+?)[.!]",
                   re.I)
_QUOTE = re.compile(r"([A-Z][a-z]+(?: [A-Z][a-z]+){0,2}) (?:said|wrote|declared|noted)[,:]?\s*"
                    r"[\"“]([^\"”]{20,200})[\"”]")
_STEPS = re.compile(r"\b(first|then|next|after that|finally)\b[, ]*", re.I)
_CONTRAST = re.compile(r"^(.{12,110}?),?\s+(?:while|whereas)\s+(.{12,110})$", re.I)
# which words a drawing stands for (whole words: "street" is not "tree")
# the specific drawings (an owl) come before the general ones (a bird)
_ICONS = [(n, rf"\b(?:{rx})\b") for n, rx in [
    *EMOJI.items(),
    ("mall", r"malls?|department stores?|storefronts?|retail\w*|shops?|"
             r"(?:grocery|big|discount|online) stores?|in(?:to)? (?:the|a|their|your) stores?"),
    ("bag", r"shopping|shoppers?|buy(?:ing|ers?)?|purchas\w+|discounts?|sales?|customers?"),
    ("telescope", r"telescopes?|observator\w+"),
    ("rocket", r"rockets?|spacecraft|space (?:mission|probe|station)s?|rovers?"),
    ("atom", r"atoms?|atomic|particles?|electrons?|nucle(?:us|ar|i)|molecul\w+|quantum"),
    ("planet", r"planets|saturn|jupiter|mars|venus|exoplanets?|orbits?"),
    ("star", r"stars?|galax\w+|supernova\w*|constellations?"),
    ("globe", r"earth(?:'s|’s)?|(?:the|our) planet(?:'s|’s)?|world|globe|global\w*|continents?"),
    ("tree", r"trees?|forests?|rainforests?|jungles?|woodlands?|canop\w+|deforestation"),
    ("mushroom", r"fung\w+|mushrooms?|mycel\w+"),
    ("leaf", r"(?<!power )(?<!nuclear )plants?|leaf|foliage|vegetation|photosynthe\w+|"
             r"botan\w+|flowers?"),
    ("butterfly", r"insects?|butterfl\w+|pollinat\w+|bees?|larvae?|caterpillars?"),
    ("bird", r"birds?|feathers?|wings?"), ("fish", r"fish|fisher\w*|sharks?|coral|reefs?"),
    ("rain", r"rain|rainfall|rainy|storms?|monsoons?|clouds?|precipitation|humid\w*|moisture"),
    ("sun", r"sun|sunlight|solar|daylight|warmth|heat"),
    ("mountain", r"mountains?|volcano\w*|alps|andes|himalaya\w*"),
    ("wave", r"oceans?|seas?|tides?|marine|waters?|rivers?|lakes?"),
    ("wheat", r"farm\w*|agricultur\w+|crops?|wheat|harvest\w*|grains?|terrac\w+"),
    ("apple", r"food(?! webs?)(?! chains?)|fruits?|nutrition|meals?|diets?|eat(?:ing)?"),
    ("brain", r"brains?|memor(?:y|ies)|minds?|cognit\w+|psycholog\w+|learn(?:ing|ers?|ed)?|"
              r"neur\w+"),
    ("heart", r"hearts?|blood|pulse|health|emotion\w*"),
    ("pill", r"medicines?|drugs?|pills?|medicinal|pharma\w+|treatments?|vaccin\w+|placebos?"),
    ("dna", r"dna|genes?|genetic\w*|genomes?|mutations?|hereditary"),
    ("microscope", r"microscop\w+|bacteria\w*|(?<!solar )cells?(?! phone)|microb\w+|"
                   r"microorganisms?|virus(?:es)?"),
    ("flask", r"chemical\w*|chemist\w*|experiments?|laborator\w+|lab|ferment\w+|catal\w+|acids?"),
    ("computer", r"computers?|software|interfaces?|digital|internet|online|websites?|screens?"),
    ("phone", r"phones?|telephones?|smartphones?|signals?|broadcast\w*|radio"),
    ("speech", r"languages?|speech|spoken|speak\w*|conversations?|communicat\w+|alphabets?"),
    ("train", r"trains?|railways?|railroads?|tunnels?|subways?"),
    ("ship", r"ships?|sail\w*|voyages?|boats?|navigat\w+"),
    ("plane", r"planes?|aircraft|airplanes?|flights?|aviation"),
    ("factory", r"factor(?:y|ies)|industr\w+|manufactur\w+|steel"),
    ("bolt", r"electric\w*|energy|lightning|voltage|batter(?:y|ies)|power plants?"),
    ("gear", r"machines?|engines?|mechani\w+|engineer\w*|technolog\w+"),
    ("coin", r"money|prices?|costs?|coins?|trade|econom\w+|profits?|dollars?|revenue|"
             r"banks?|banking"),
    ("temple", r"temples?|empires?|ancient|greeks?|romans?|government\w*|parliament|architect\w+|"
               r"monuments?|museums?"),
    ("crown", r"kings?|queens?|emperors?|royal|monarch\w*|pharaohs?|dynast\w+"),
    ("scroll", r"laws?|treat(?:y|ies)|manuscripts?|documents?|letters?|decrees?|"
               r"archives?"),
    ("book", r"books?|wrote|papers?|journals?|published|library|libraries|textbooks?"),
    ("music", r"music\w*|songs?|melod\w+|rhythm\w*|hip-hop|jazz"),
    ("palette", r"paint\w*|artists?|art|colou?rs?|cubis\w+|impressionis\w+"),
    ("ball", r"football|soccer|volleyball|sports?|athletes?"),
    ("medal", r"medals?|prizes?|awards?|champions?|olympic\w*|marathons?|nobel"),
    ("ruler", r"measur\w+|length|metres?|meters?|kilograms?"),
    ("lightbulb", r"ideas?|invent\w+|insights?|discover\w+"),
    ("clock", r"times?|clocks?|hours?|minutes?|centur(?:y|ies)|decades?|intervals?|days?|weeks?"),
    ("people", r"people|crowds?|communit\w+|societ(?:y|ies)|students?|children|population|"
               r"citizens?|scientists?|researchers?"),
    ("magnifier", r"stud(?:y|ies|ied)|observ\w+|research\w*|evidence|analy\w+"),
]]
_SETTINGS = [(n, rf"\b(?:{rx})\b") for n, rx in [
    ("forest", r"rainforests?|forests?|jungles?|woodlands?"),
    ("space", r"galax\w+|stars?|universe|cosmos|planets|black holes?|solar system|moons?|"
              r"outer space|spacecraft|astronom\w+"),
    ("ocean", r"oceans?|seas?|marine|coral|reefs?|underwater|undersea"),
    ("mountains", r"mountains?|alps|andes|himalaya\w*|glaciers?|highlands?"),
    ("desert", r"deserts?|sahara|dunes?|arid"),
    ("city", r"cit(?:y|ies)|urban|downtown|skyscrapers?|streets?|streetlights?|suburb\w*"),
    ("farm", r"farms?|farming|farmers?|agricultur\w+|crops?|harvest\w*"),
]]


ICON_GAP = 6
# drawings of ideas rather than things: alone they are fine, in a group they say little
_IDEAS = {"clock", "people", "magnifier", "lightbulb", "globe", "ruler", "gear", "scroll", "speech",
          "book", "heart", "chart", "chart-down", "handshake", "target", "briefcase", "clipboard",
          "hourglass", "school", "graduation"}


def icons_in(text: str) -> list[tuple[str, str]]:
    """(drawing, the text's own word) in the order the words appear; one word gives one
    drawing and one drawing appears once."""
    found = []
    for rank, (n, rx) in enumerate(_ICONS):
        if m := re.search(rx, text, re.I):
            found.append((m.start(), rank, n, m.group(0)))
    out: list[tuple[str, str]] = []
    taken: set[int] = set()
    for start, _r, n, word in sorted(found):
        if start not in taken:
            taken.add(start)
            out.append((n, word))
    return out


def _countries(text: str) -> list[str]:
    d = _country_data()
    found = []
    for n in sorted([*d["names"], *d["aliases"]], key=len, reverse=True):
        if len(n) > 3 and re.search(rf"\b{re.escape(n)}\b", text):
            c = country_name(n)
            if c and c not in found:
                found.append(c)
            text = re.sub(rf"\b{re.escape(n)}\b", " ", text)
    return found


def _special(sc, category: str) -> tuple[str, dict] | None:
    """A scene type that states exactly what the narration says (verbatim pieces)."""
    text = " ".join(sc.narration.split())
    if (m := _MYTH.search(text)) and len(m.group(1)) <= 150 and len(m.group(2)) <= 150:
        return "MythVsFact", {"myth": m.group(1).strip(), "fact": m.group(2).strip()}
    if m := _QUOTE.search(text):
        return "QuoteCard", {"quote": m.group(2).strip(), "attribution": m.group(1)}
    parts = _STEPS.split(text)  # [before, keyword, text, keyword, text, ...]
    steps = [_clip(re.sub(r",?\s+(and|but)$", "", parts[i + 1].strip(" ,.;")), 58)
             for i in range(1, len(parts) - 1, 2) if parts[i + 1].strip(" ,.;")]
    if len(steps) >= 3:
        return "ProcessFlow", {"steps": steps[:6]}
    if (m := _CONTRAST.match(text.rstrip("."))):
        return "SplitScreen", {"left": {"text": m.group(1)}, "right": {"text": m.group(2)}}
    countries = _countries(text)
    if countries and (category == "WHERE" or len(countries) >= 2):
        return ("MapZoom", {"country": countries[0], "label": _clip(text, 70)}) \
            if len(countries) == 1 else \
            ("WorldMap", {"highlights": countries[:8], "label": _clip(text, 70)})
    return None


def plan_scenes(script: Script, fmt: str, category: str, question: str,
                topic_id: str = "", date: str = "", brand: str = "5WKnow",
                slogan: str = "Five Questions. Five Answers. Every Day.",
                data: dict[str, dict] | None = None, hook: str = "", answer: str = ""
                ) -> ScenePlan:
    """Deterministic plan (no model; on-screen text verbatim from the script/question):
    question first, answer last, then by what each scene says — myth vs fact, a quote,
    steps, a contrast, countries (map), a timeline of three or more years, a ranking of the
    script's #5..#1 items, numbers with units (Counter) or alone (BigNumber), a landscape
    the scene is set in, two or three objects it names, one object, or a text card; a
    drawing is not shown again for ICON_GAP drawings and neighbours never look the same.

    ``data`` (visual_data.build): evidence-backed chart/comparison/diagram scenes per scene
    id, made only from verified claims; they come before the text-based choices."""
    data = data or {}
    scenes = script.scenes
    events = _year_events(script)
    timeline_at = events[0][0] if len({y for _s, y, _l in events}) >= 3 else None
    ranked = [(sc, int(sc.badge[1:])) for sc in scenes if re.fullmatch(r"#\d+", sc.badge)]
    rank_at = min(ranked, key=lambda x: x[1])[0].id if len(ranked) >= 3 else None
    plan: list[PlanScene] = []
    wps, styles, cards = 2.4, ["marker", "card", "lines", "bold", "quote"], 0
    recent: list[str] = []  # drawings already shown, in order
    places: list[str] = []  # landscapes already shown
    place_at = row_at = -9
    # the scene that tells the answer gets the answer card (else the last scene)
    said = [i for i, sc in enumerate(scenes) if i and answer and (
        sc.narration in answer or answer in sc.narration)]
    answer_at = said[0] if said else len(scenes) - 1
    for i, sc in enumerate(scenes):
        planned = round(len(sc.narration.split()) / wps, 2)
        prev = plan[-1].type if plan else ""
        claim_ids = list(sc.claim_ids)
        if i == 0:
            kind, props = "QuestionReveal", {"question": question[:160], "category": category}
            if hook and hook.strip().lower() != question.strip().lower():
                # what the topic looks like, drawn around the hook
                seen = dict.fromkeys(n for n, _w in [*icons_in(f"{hook} {question}"), *icons_in(
                    sc.narration)] if n not in _IDEAS)
                props |= {"hook": hook[:100], "icons": list(seen)[:3]}
        elif i == answer_at and len(scenes) > 2:
            kind, props = "AnswerReveal", {"answer": _clip(sc.narration, 160),
                                           "category": category}
        elif sc.id == timeline_at:
            ev = sorted({(y, lab) for _s, y, lab in events}, key=lambda e: int(e[0]))[:5]
            kind, props = "Timeline", {"events": [{"year": y, "label": lab} for y, lab in ev]}
        elif sc.id == rank_at:
            items = sorted(ranked, key=lambda x: -x[1])
            kind, props = "Ranking", {"metric": _clip(script.title, 70), "items": [
                {"rank": r, "label": _clip(x.overlay or x.narration, 50)} for x, r in items][:10]}
        elif sc.id in data and (data[sc.id]["type"] != prev or prev == "ImageReveal"):
            kind, props = data[sc.id]["type"], data[sc.id]["props"]
            claim_ids = sorted({*sc.claim_ids, *data[sc.id].get("claim_ids", [])})
        elif (sp := _special(sc, category)) and sp[0] != prev:
            kind, props = sp
        elif (m := _UNIT_NUM.search(sc.narration)) and prev != "Counter":
            after = sc.narration[m.end():].strip(" ,.;:")
            kind, props = "Counter", {"value": m.group(1), "unit": m.group(2),
                                      "label": _clip(after, 70) if after else ""}
        elif (num := _number_in(sc.narration)) and prev != "BigNumber":
            kind, props = "BigNumber", {"value": num[0], "label": num[1]}
        else:
            text = sc.overlay if len(sc.overlay.split()) >= 3 else _clip(sc.narration, 120)
            # what is drawn belongs to the words on screen first, then to the scene
            fresh = [(n, w) for n, w in dict(
                (x[0], x) for x in [*icons_in(text), *icons_in(sc.narration)]).values()
                if n not in recent[-ICON_GAP:] and recent.count(n) < (2 if fmt == "short" else 3)]
            place = next((n for n, rx in _SETTINGS if re.search(rx, text, re.I)
                          and n not in places[-2:] and places.count(n) < 3), None)
            row = [(n, w) for n, w in fresh if len(w) <= 20 and n not in _IDEAS][:3]
            if place and prev != "SceneryAnimation" and (not places or i - place_at >= 4):
                kind, props = "SceneryAnimation", {
                    "setting": place, "caption": text,
                    "rain": bool(re.search(r"\brain(?:fall|y|s)?\b", sc.narration, re.I))}
                places.append(place)
                place_at = i
            elif len(row) >= 2 and prev != "ObjectRow" and i - row_at >= 3:
                kind, props = "ObjectRow", {
                    "items": [{"icon": n, "label": w} for n, w in row], "caption": text}
                recent += [n for n, _w in row]
                row_at = i
            elif fresh and prev != "ObjectAnimation":
                kind, props = "ObjectAnimation", {"icon": fresh[0][0], "caption": text}
                recent.append(fresh[0][0])
            else:
                kind, props = "FactCard", {"text": text, "label": category,
                                           "style": styles[cards % len(styles)]}
                cards += 1
        plan.append(PlanScene(scene_id=sc.id, type=kind, props=props,
                              claim_ids=claim_ids, planned_s=planned))
    # a plain text card loses viewers in the first second: show the first photo behind it
    own = data.get(scenes[0].id, {}) if scenes else {}
    first = own["props"] if own.get("type") == "ImageReveal" and own["props"].get("src") else \
        next((p.props for p in plan if p.type == "ImageReveal" and p.props.get("src")), None)
    if plan and plan[0].type == "QuestionReveal" and first:
        plan[0].props |= {"photo": str(first["src"])[:200],
                          "credit": str(first.get("credit", ""))[:140]}
    chapters =_chapters(script, fmt) if fmt == "long" else []
    return validate_plan({
        "topic_id": topic_id, "date": date, "category": category, "title": script.title,
        "format": fmt, "claim_ids": [c.id for c in script.claims],
        "source_ids": sorted({s for c in script.claims for s in c.source_ids}),
        "chapters": chapters, "scenes": [p.model_dump() for p in plan],
        "outro": {"brand": brand, "slogan": slogan}})


def _chapters(script: Script, fmt: str) -> list[dict]:
    """Long videos: a chapter every few scenes (6 in a full-length script), titled with
    that scene's overlay or its opening words; YouTube needs the first at 0:00 and at
    least three."""
    every = max(2, min(6, len(script.scenes) // 4))
    out = [{"title": "The question", "scene_id": script.scenes[0].id}]
    for i in range(every, len(script.scenes) - 1, every):
        sc = script.scenes[i]
        title = sc.overlay if len(sc.overlay.split()) >= 2 else _clip(sc.narration, 48)
        out.append({"title": title.rstrip("."), "scene_id": sc.id})
    if len(script.scenes) > 2:
        out.append({"title": "The answer", "scene_id": script.scenes[-1].id})
    return out


def with_timing(plan: ScenePlan, timing: VoiceTiming, fps: int) -> ScenePlan:
    """Fill measured frames (real narration timing) and chapter start times."""
    by_id = {t.scene_id: t for t in timing.scenes}
    data = plan.model_dump()
    for s in data["scenes"]:
        t = by_id.get(s["scene_id"])
        if t:
            s["start_frame"], s["end_frame"] = round(t.start * fps), round(t.end * fps)
    for c in data["chapters"]:
        t = by_id.get(c["scene_id"])
        c["start_s"] = round(t.start, 2) if t else None
    if data["chapters"]:
        data["chapters"][0]["start_s"] = 0.0
    return validate_plan(data)


def chapter_lines(plan: ScenePlan, min_gap_s: float = 10.0) -> list[str]:
    """YouTube chapter lines ("0:00 Title") from measured starts; chapters closer than
    ``min_gap_s`` are merged (YouTube requires >= 10 s each); [] if fewer than three."""
    kept: list[tuple[float, str]] = []
    for c in plan.chapters:
        if c.start_s is None:
            continue
        if kept and c.start_s - kept[-1][0] < min_gap_s:
            continue
        kept.append((c.start_s, c.title))
    if len(kept) < 3:
        return []
    return [f"{int(t // 60)}:{int(t % 60):02d} {title}" for t, title in kept]
