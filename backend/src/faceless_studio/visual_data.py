"""Evidence-backed visual data layer (master prompt V2 §15).

Charts, comparisons, diagrams, orbits and name cards are built **only** from the text of
claims that passed the evidence check for the current script (status verified or
primary). Numbers are parsed with ``quantities`` (value, scale, percent, currency, unit);
labels are words of the same claim. When anything is ambiguous the scene is not made (the
planner falls back to its text scenes): nothing is estimated, rounded into a new fact or
invented. Every data scene records its claim id, source ids and sites in
``visual_data.json`` (provenance) and shows a source note on screen.

Scene types made here: BarChart, LineChart, PieChart, SizeComparison, DistanceComparison,
CrossSection, ScientificDiagram, OrbitAnimation, PortraitCard; ImageReveal is used only
when the job supplies a licensed image with its credit (``images``).
"""

from __future__ import annotations

import re
from typing import Any

from . import quantities as Q
from .schemas import Script

VERBS = {"is", "are", "was", "were", "has", "have", "had", "measures", "measured", "reaches",
         "reached", "covers", "covered", "weighs", "weighed", "lies", "sits", "takes", "took",
         "holds", "held", "spans", "spanned", "grew", "rose", "fell", "dropped", "contains",
         "counts", "makes", "made", "accounts", "stands", "stood", "orbits",
         "travels", "moves", "runs", "stretches", "about", "around", "nearly", "roughly"}
LEAD = {"the", "a", "an", "its", "their", "his", "her", "while", "whereas", "and", "but",
        "than", "with", "of", "to", "by", "only", "just", "in", "at"}
CLAUSE = re.compile(r"[,;:]|\b(?:while|whereas|and|but|compared with|compared to|than)\b",
                    re.I)
SIZE_DIMS = ("length", "mass", "area", "volume", "people", "species")
FACTORS = {k.lower(): v[1] for k, v in Q.UNITS.items()}


_AFTER_SKIP = {"of", "in", "at", "by", "per", "from", "to", "for", "on", "than", "more",
               "less", "over", "under", "and", "or", "the", "a", "an", "is", "are", "was",
               "were", "times", "percent", "cent"}
_HAS = {"contains", "contained", "includes", "included", "has", "had", "holds", "comprises"}


def _label_after(text: str, q: Q.Quantity) -> str | None:
    """"…contains 78.08% nitrogen, 20.95% oxygen" → "Nitrogen": the words right after the
    figure (and its unit), up to the next comma/"and"."""
    rest = text[q.end:]
    if q.unit_word:
        rest = re.sub(rf"^\s*{re.escape(q.unit_word)}", "", rest)
    seg = re.split(r"[,;:.()]|\band\b|\bor\b", rest, maxsplit=1)[0]
    words = re.findall(r"[A-Za-z][A-Za-z'’-]*", seg)
    if not words or words[0].lower() in _AFTER_SKIP or words[0].lower() in VERBS:
        return None
    out = []
    for w in words[:3]:
        if w.lower() in VERBS or w.lower() in _AFTER_SKIP:
            break
        out.append(w)
    label = " ".join(out)
    return label[0].upper() + label[1:] if 0 < len(label) <= 34 else None


def _label(text: str, q: Q.Quantity) -> str | None:
    """The subject of the clause that states ``q``: "The Moon is about 384,400 km" → "Moon";
    or the words after it when the clause only lists figures ("contains 78% nitrogen")."""
    before = text[:q.start]
    tail = re.findall(r"[A-Za-z]+", before[-40:])
    if (tail and tail[-1].lower() in _HAS) or not re.search(r"[A-Za-z]", CLAUSE.split(
            before)[-1] if before else ""):
        after = _label_after(text, q)
        if after:
            return after
    cuts = [m.end() for m in CLAUSE.finditer(before)]
    clause = before[cuts[-1] if cuts else 0:]
    clause = re.sub(r"\b(in|by|from|since)\s+\d{3,4}s?\b", " ", clause)  # "in 1950" ≠ subject
    words = re.findall(r"[A-Za-z][A-Za-z'’-]*", clause)
    out: list[str] = []
    for w in words:
        if w.lower() in VERBS:
            break
        out.append(w)
    while out and out[0].lower() in LEAD:
        out.pop(0)
    while out and out[-1].lower() in LEAD:
        out.pop()
    label = " ".join(out).strip()
    if not label or len(label) > 34 or len(out) > 5:
        return None
    return label[0].upper() + label[1:]


def _unit_text(q: Q.Quantity) -> str:
    if q.kind == "percent":
        return "%"
    if q.kind == "currency":
        return q.currency
    return q.unit_word


def _in_unit(q: Q.Quantity, unit_word: str) -> float:
    """``q`` expressed in ``unit_word`` (same dimension)."""
    if not unit_word or q.unit.startswith("temp"):
        return q.display
    return q.value / FACTORS[unit_word.lower()]


def _labelled(text: str) -> list[tuple[str, Q.Quantity]]:
    out = []
    for q in Q.parse(text):
        if q.kind in ("year", "decade") or q.bound:
            continue
        lab = _label(text, q)
        if lab:
            out.append((lab, q))
    return out


def _group(items: list[tuple[str, Q.Quantity]]) -> list[tuple[str, Q.Quantity]]:
    """The largest set of comparable quantities (same kind, dimension and currency) with
    distinct labels."""
    groups: dict[tuple, list[tuple[str, Q.Quantity]]] = {}
    for lab, q in items:
        groups.setdefault((q.kind, q.unit, q.currency), []).append((lab, q))
    best = max(groups.values(), key=len, default=[])
    seen, out = set(), []
    for lab, q in best:
        if lab.lower() not in seen:
            seen.add(lab.lower())
            out.append((lab, q))
    return out


def _note(sites: list[str]) -> str:
    """Where the numbers come from (the scene adds "Source:" itself)."""
    return (", ".join(sites) if sites else "verified research")[:90]


def _round(v: float) -> float:
    return float(f"{v:.6g}")


# ---------------------------------------------------------------- builders
def line_chart(text: str, sites: list[str]) -> tuple[str, dict] | None:
    """(year, value) pairs: each value with the nearest year stated before it."""
    qs = Q.parse(text)
    pts, year = [], None
    for q in qs:
        if q.kind == "year":
            year = q
            continue
        if year is not None and q.kind not in ("decade",) and not q.bound:
            pts.append((str(int(year.value)), q))
            year = None
    if len(pts) < 3:
        return None
    k = (pts[0][1].kind, pts[0][1].unit, pts[0][1].currency)
    if any((q.kind, q.unit, q.currency) != k for _y, q in pts):
        return None
    unit = _unit_text(pts[0][1])
    return "LineChart", {"title": _title(text), "unit": unit, "source_note": _note(sites),
                         "points": [{"label": y, "value": _round(_in_unit(q, unit))}
                                    for y, q in pts][:20]}


def pie_chart(text: str, sites: list[str]) -> tuple[str, dict] | None:
    items = [(lab, q) for lab, q in _labelled(text) if q.kind == "percent"]
    if len(items) < 2 or len({lab.lower() for lab, _ in items}) < len(items):
        return None
    total = sum(q.display for _, q in items)
    if total > 100.5 or any(q.display < 0 for _, q in items):
        return None  # shares of different wholes, not one pie
    slices = [{"label": lab, "value": _round(q.display)} for lab, q in items]
    if total < 99.5:
        slices.append({"label": "Other / not stated", "value": _round(100 - total)})
    if len(slices) > 6:
        return None
    return "PieChart", {"title": _title(text), "unit": "%", "source_note": _note(sites),
                        "slices": slices}


def bar_chart(text: str, sites: list[str]) -> tuple[str, dict] | None:
    g = _group(_labelled(text))
    if not 3 <= len(g) <= 8:
        return None
    unit = _unit_text(g[0][1])
    return "BarChart", {"title": _title(text), "unit": unit, "source_note": _note(sites),
                        "items": [{"label": lab, "value": _round(_in_unit(q, unit))}
                                  for lab, q in g]}


def comparison(text: str, sites: list[str]) -> tuple[str, dict] | None:
    g = _group(_labelled(text))
    if len(g) != 2 or g[0][1].unit not in SIZE_DIMS or \
            any(q.value <= 0 for _, q in g):
        return None
    (la, a), (lb, b) = g
    unit = a.unit_word
    va, vb = _in_unit(a, unit), _in_unit(b, unit)
    ratio = max(va, vb) / min(va, vb)
    kind = "DistanceComparison" if a.unit == "length" and re.search(
        r"\b(away|from|distance|far|apart|between)\b", text, re.I) else "SizeComparison"
    return kind, {"a": {"label": la, "value": _round(va)}, "b": {"label": lb, "value": _round(vb)},
                  "unit": unit, "to_scale": ratio <= 100}


_LIST = re.compile(r"(?:made (?:up )?of|consists? of|composed of|layers?(?: are)?:?|"
                   r"stages?(?: are)?:?|phases?(?: are)?:?|parts?(?: are)?:?)\s+"
                   r"((?:[\w' -]{2,34},\s+)+(?:and\s+)?[\w' -]{2,34})", re.I)
_SHAPES = [("atom", r"\batoms?\b|proton|neutron|electron|nucle"),
           ("cell", r"\bcells?\b|membrane|cytoplasm"),
           ("cycle", r"\bcycle\b"),
           ("layers", r"\blayers?\b|crust|mantle|\bcore\b|atmosphere|stratum|strata")]


def _parts(text: str) -> list[str]:
    m = _LIST.search(text)
    if not m:
        return []
    raw = re.split(r",\s+(?:and\s+)?|\s+and\s+", m.group(1).strip(" ."))
    parts = [re.sub(r"^(the|a|an)\s+", "", p.strip(), flags=re.I) for p in raw if p.strip()]
    return parts if 2 <= len(parts) <= 6 and all(1 <= len(p) <= 34 for p in parts) else []


def cross_section(text: str, sites: list[str]) -> tuple[str, dict] | None:
    if not re.search(r"\blayers?\b|crust|mantle|core|thick", text, re.I):
        return None
    g = [(lab, q) for lab, q in _labelled(text) if q.unit == "length" and q.value > 0]
    if not 2 <= len(g) <= 7:
        return None
    unit = g[0][1].unit_word
    th = [_in_unit(q, unit) for _, q in g]
    return "CrossSection", {"title": _title(text, 60), "to_scale": max(th) / min(th) <= 20,
                            "layers": [{"label": lab, "thickness": _round(t)}
                                       for (lab, _), t in zip(g, th, strict=True)]}


def diagram(text: str) -> tuple[str, dict] | None:
    shape = next((s for s, rx in _SHAPES if re.search(rx, text, re.I)), None)
    parts = _parts(text)
    if not shape or not parts:
        return None
    return "ScientificDiagram", {"title": _title(text, 60), "shape": shape,
                                 "parts": [{"label": p} for p in parts]}


_ORBIT = re.compile(r"\b(?:[Tt]he\s+)?([A-Z][a-z]+(?: [A-Z][a-z]+)?) (?:orbits|circles|revolves "
                    r"around) (?:the\s+)?([A-Z][a-z]+(?: [A-Z][a-z]+)?)")


def orbit(text: str) -> tuple[str, dict] | None:
    m = _ORBIT.search(text)
    if not m:
        return None
    return "OrbitAnimation", {"center": m.group(2), "to_scale": False,
                              "bodies": [{"label": m.group(1), "period": 1.0}]}


_PERSON = re.compile(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+){1,3}) \((\d{3,4})\s*[–-]\s*(\d{3,4})?\)")


def portrait(text: str) -> tuple[str, dict] | None:
    m = _PERSON.search(text)
    if not m:
        return None
    years = f"{m.group(2)}–{m.group(3) or ''}"
    after = text[m.end():].strip(" ,.;")
    role = re.match(r"(?:was |, )?(?:an? |the )?([a-z][\w -]{3,60}?)(?:[,.;]|$| who)", after)
    return "PortraitCard", {"name": m.group(1), "years": years,
                            "role": role.group(1).strip() if role else ""}


def _title(text: str, n: int = 70) -> str:
    """The claim's own words: its first clause, or its opening words when that clause is
    too short to say anything ("By mole fraction")."""
    from .scene_plan import _clip
    t = _clip(text, n)
    if len(t) >= 20:
        return t
    out = ""
    for w in " ".join(text.split()).split():
        if len(out) + len(w) + 2 > n:
            return f"{out}…"
        out = f"{out} {w}".strip()
    return out


BUILDERS = (line_chart, pie_chart, cross_section, bar_chart, comparison)


def data_scene(text: str, sites: list[str], category: str) -> tuple[str, dict] | None:
    """The best evidence-backed scene for one verified claim's text, or None."""
    for b in BUILDERS:
        r = b(text, sites)
        if r:
            return r
    for b in (diagram, orbit):
        r = b(text)
        if r:
            return r
    if category == "WHO":
        return portrait(text)
    return None


def build(script: Script, evidence: dict | None, category: str,
          images: dict[str, dict] | None = None) -> dict[str, Any]:
    """Per scene: a data scene from the scene's *verified* claims (first that yields one),
    with provenance. ``evidence``: the job's current evidence report (None → nothing)."""
    from .scene_plan import REGISTRY
    out: dict[str, Any] = {"scenes": {}, "skipped_unverified": [], "method": __doc__.split(
        "\n\n")[0].replace("\n", " ")}
    for sc in script.scenes:
        if images and sc.id in images:  # licensed photos do not depend on the evidence
            out["scenes"][sc.id] = {"type": "ImageReveal", "props": images[sc.id],
                                    "claim_ids": [],
                                    "provenance": "licensed image supplied for this job"}
    if not evidence:
        return out
    status = {c["claim_id"]: c for c in evidence.get("claims", [])}
    claims = {c.id: c for c in script.claims}
    for sc in script.scenes:
        if images and sc.id in images:
            continue
        cids, linked = list(sc.claim_ids), "cited by the scene"
        if not cids:  # the writer did not link claims: a claim whose figures (2+) are all
            mine = Q.keys(sc.narration)  # stated in this scene's narration belongs to it
            cids = [c.id for c in script.claims
                    if len(Q.keys(c.text)) >= 2 and Q.keys(c.text) <= mine]
            linked = "figures of the claim all stated in the scene"
        for cid in cids:
            ev = status.get(cid)
            claim = claims.get(cid)
            if not ev or not claim:
                continue
            if ev["status"] not in ("verified", "primary"):
                out["skipped_unverified"].append(cid)
                continue
            r = data_scene(claim.text, ev.get("sites", []), category)
            if not r:
                continue
            kind, props = r
            try:
                props = REGISTRY[kind].model_validate(props).model_dump()
            except Exception as e:  # noqa: BLE001 (props failed the schema: no scene)
                out.setdefault("rejected", []).append({"claim_id": cid, "type": kind,
                                                       "why": str(e)[:200]})
                continue
            out["scenes"][sc.id] = {"type": kind, "props": props, "claim_ids": [cid],
                                    "linked": linked,
                                    "sources": ev.get("supported_by", []),
                                    "sites": ev.get("sites", []), "claim": claim.text}
            break
    return out
