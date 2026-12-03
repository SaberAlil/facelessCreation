"""Numbers with their meaning, for the evidence check (master prompt V2 §9.1).

A bare digit string is not a fact: "3.14" ≠ "314", "-10" ≠ "10", "10%" ≠ "10",
"$5 million" ≠ "€5 million" ≠ "5 billion", "10 km" ≠ "10 miles", "about 1.5 million" is
approximate. ``parse`` turns text into ``Quantity`` records and ``matches`` decides whether
a claim's quantity is supported by a source's quantity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12,
          "k": 1e3, "m": 1e6, "bn": 1e9, "mn": 1e6}
CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR"}
CURRENCY_WORDS = {"dollar": "USD", "dollars": "USD", "usd": "USD", "euro": "EUR",
                  "euros": "EUR", "eur": "EUR", "pound": "GBP", "pounds": "GBP", "gbp": "GBP",
                  "yen": "JPY", "jpy": "JPY", "rupee": "INR", "rupees": "INR", "inr": "INR",
                  "francs": "CHF", "chf": "CHF", "yuan": "CNY", "cny": "CNY"}
# unit word → (dimension, factor to the dimension's base unit)
UNITS: dict[str, tuple[str, float]] = {}
for names, dim, f in [
    (("mm", "millimetre", "millimetres", "millimeter", "millimeters"), "length", 1e-3),
    (("cm", "centimetre", "centimetres", "centimeter", "centimeters"), "length", 1e-2),
    (("m", "metre", "metres", "meter", "meters"), "length", 1.0),
    (("km", "kilometre", "kilometres", "kilometer", "kilometers"), "length", 1e3),
    (("mi", "mile", "miles"), "length", 1609.344),
    (("ft", "foot", "feet"), "length", 0.3048),
    (("inch", "inches"), "length", 0.0254),
    (("au",), "length", 1.495978707e11),
    (("light-year", "light-years", "ly"), "length", 9.4607e15),
    (("g", "gram", "grams"), "mass", 1e-3),
    (("kg", "kilogram", "kilograms"), "mass", 1.0),
    (("t", "tonne", "tonnes", "ton", "tons"), "mass", 1e3),
    (("lb", "lbs", "pound-mass"), "mass", 0.45359237),
    (("s", "sec", "second", "seconds"), "time", 1.0),
    (("min", "minute", "minutes"), "time", 60.0),
    (("h", "hr", "hour", "hours"), "time", 3600.0),
    (("day", "days"), "time", 86400.0),
    (("week", "weeks"), "time", 604800.0),
    (("month", "months"), "time", 2629800.0),
    (("year", "years"), "time", 31557600.0),
    (("km/h", "kph", "kmh"), "speed", 1 / 3.6),
    (("mph",), "speed", 0.44704),
    (("m/s",), "speed", 1.0),
    (("°c", "celsius"), "temp_c", 1.0),
    (("°f", "fahrenheit"), "temp_f", 1.0),
    (("k", "kelvin"), "temp_k", 1.0),
    (("km²", "km2", "sq km", "square kilometres", "square kilometers"), "area", 1e6),
    (("m²", "m2", "square metres", "square meters"), "area", 1.0),
    (("square feet", "square foot", "sq ft"), "area", 0.09290304),
    (("square miles", "square mile", "sq mi"), "area", 2589988.110336),
    (("acre", "acres"), "area", 4046.8564224),
    (("ha", "hectare", "hectares"), "area", 1e4),
    (("l", "litre", "litres", "liter", "liters"), "volume", 1.0),
    (("w", "watt", "watts"), "power", 1.0),
    (("kw", "kilowatt", "kilowatts"), "power", 1e3),
    (("people", "persons", "inhabitants", "residents"), "people", 1.0),
    (("species",), "species", 1.0),
]:
    for n in names:
        UNITS[n] = (dim, f)
# words that make a value approximate / a bound
APPROX = ("about", "around", "approximately", "roughly", "nearly", "almost", "some",
          "circa", "c.", "an estimated", "estimated", "close to", "up to", "~")
LOWER = ("more than", "over", "at least", "upwards of", "above", "exceeding")
UPPER = ("less than", "under", "fewer than", "below", "at most", "no more than")

_NUM_RE = re.compile(
    r"(?P<pre>(?:[$€£¥₹]|\b(?:usd|eur|gbp|chf)\s?)?)"
    r"(?P<sign>[-−–]|\bminus\s)?"
    r"(?P<num>(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.,])\d+(?:\.\d+)?)"
    r"(?P<pct>\s?%|\s?per\s?cent\b|\s?percent\b)?"
    r"(?P<scale>\s?(?:thousand|million|billion|trillion|bn|mn)\b|(?<=\d)[km]\b)?"
    r"(?P<s>s\b)?",  # decades: 1960s
    re.I)
_UNIT_RE = re.compile(r"\s?(" + "|".join(sorted((re.escape(u) for u in UNITS), key=len,
                                                  reverse=True)) + r")(?![\w²])", re.I)
_CUR_AFTER = re.compile(r"\s?(" + "|".join(CURRENCY_WORDS) + r")\b", re.I)


@dataclass(frozen=True)
class Quantity:
    value: float            # in base units (scale applied; unit converted)
    raw: str                # the text matched
    kind: str               # number | percent | currency | year | decade
    unit: str = ""          # dimension ("length", ...) or "" for a bare number
    currency: str = ""
    approx: bool = False
    bound: str = ""         # "" | "lower" (more than) | "upper" (less than)
    precision: float = 0.0  # half of the last significant step, in base units
    unit_word: str = ""     # the unit as written ("km", "miles")
    display: float = 0.0    # value with sign and scale, in the written unit
    start: int = 0          # position in the parsed text
    end: int = 0            # end of the number (with %, scale), before any unit word
    decimals: int = 0       # decimals as written ("78.08" → 2)

    def describe(self) -> str:
        return self.raw


def _precision(num: str, scale: float, factor: float) -> float:
    """Half of the last significant digit: "1.5 million" → 50,000; "300" → 50."""
    digits = num.replace(",", "")
    if "." in digits:
        step = 10 ** -len(digits.split(".")[1])
    else:
        stripped = digits.rstrip("0")
        step = 10 ** (len(digits) - len(stripped)) if stripped else 1
    return step * scale * factor / 2


def parse(text: str) -> list[Quantity]:
    """Every quantity in ``text`` with sign, scale, percent, currency, unit and hedging."""
    out: list[Quantity] = []
    # thin / no-break spaces as thousands separators ("384 399 km" on Wikipedia) → ","
    # (same length, so positions in the text stay valid)
    text = re.sub(r"(?<=\d)[\u2009\u202f\u00a0](?=\d{3}(?!\d))", ",", text)
    for m in _NUM_RE.finditer(text):
        num = m.group("num")
        before = text[max(0, m.start() - 24):m.start()].lower()
        after = text[m.end():m.end() + 24]
        value = float(num.replace(",", ""))
        sign = -1 if m.group("sign") else 1
        scale_w = (m.group("scale") or "").strip().lower()
        scale = SCALES.get(scale_w, 1.0)
        pre = (m.group("pre") or "").strip().lower()
        currency = CURRENCY_SYMBOLS.get(pre, CURRENCY_WORDS.get(pre, ""))
        kind, unit, factor, unit_word = "number", "", 1.0, ""
        rest = after
        if not currency:
            cm = _CUR_AFTER.match(after)
            if cm:
                currency = CURRENCY_WORDS[cm.group(1).lower()]
                rest = after[cm.end():]
        ppm = re.match(r"\s?(ppm|parts per million)\b", after, re.I)
        if m.group("pct"):
            kind = "percent"
        elif ppm and not scale_w:  # 9,340 ppm = 0.934 % (exact conversion)
            kind, factor = "percent", 1e-4
        elif currency:
            kind = "currency"
        elif m.group("s") and len(num) == 4 and not scale_w:
            kind = "decade"
        else:
            um = _UNIT_RE.match(rest)
            if um:
                unit_word = um.group(1)
                unit, factor = UNITS[unit_word.lower()]
            elif re.fullmatch(r"1\d{3}|20\d{2}", num) and sign > 0 and not scale_w:
                kind = "year"
        approx = any(re.search(rf"(^|\W){re.escape(w)}\s*$", before) for w in APPROX)
        bound = "lower" if any(before.rstrip().endswith(w) for w in LOWER) else \
            "upper" if any(before.rstrip().endswith(w) for w in UPPER) else ""
        # temperatures: no conversion between scales
        base = value * sign if unit.startswith("temp") else value * sign * scale * factor
        out.append(Quantity(base, m.group(0).strip(), kind, unit, currency, approx, bound,
                            _precision(num, scale, factor if not unit.startswith("temp")
                                       else 1.0), unit_word,
                            value * sign * scale * (factor if kind == "percent" else 1.0),
                            m.start("num"), m.end(),
                            len(num.split(".")[1]) if "." in num else 0))
    return out


def matches(claim: Quantity, source: Quantity) -> tuple[bool, str]:
    """Is ``claim`` supported by ``source``? (ok, reason when not)."""
    if claim.kind != source.kind and not ({claim.kind, source.kind} <= {"number", "year"}):
        return False, f"{claim.raw}: {claim.kind} vs {source.kind} {source.raw}"
    if claim.currency and source.currency and claim.currency != source.currency:
        return False, f"{claim.raw}: currency {claim.currency} vs {source.currency}"
    if claim.currency and not source.currency:
        return False, f"{claim.raw}: source gives no currency"
    if claim.unit and source.unit and claim.unit != source.unit:
        return False, f"{claim.raw}: unit {claim.unit} vs {source.unit}"
    if claim.unit and not source.unit:
        return False, f"{claim.raw}: source gives no unit"
    c, s = claim.value, source.value
    if (c < 0) != (s < 0):
        return False, f"{claim.raw}: sign differs from {source.raw}"
    if claim.bound == "lower":
        return (s > c or (source.bound == "lower" and abs(s - c) <= 1e-9 * max(1, abs(c))),
                f"{claim.raw}: source {source.raw} is not above it")
    if claim.bound == "upper":
        return (s < c or (source.bound == "upper" and abs(s - c) <= 1e-9 * max(1, abs(c))),
                f"{claim.raw}: source {source.raw} is not below it")
    if source.bound:
        return False, f"{claim.raw}: source only gives a bound ({source.raw})"
    tol = 1e-9 * max(1.0, abs(c))
    if claim.approx:  # "about 1.5 million" is right for 1,520,000
        tol = max(tol, claim.precision)
    if abs(c - s) <= tol:
        if source.approx and not claim.approx:
            return False, f"{claim.raw}: source value is approximate ({source.raw}); say 'about'"
        return True, ""
    if _rounded(claim, source):
        return True, ""
    return False, f"{claim.raw} ≠ {source.raw}"


def _rounded(claim: Quantity, source: Quantity) -> bool:
    """The claim states the source's figure rounded to the claim's own written decimals
    ("78.08%" for 78.084 %, "0.93%" for 9,340 ppm). Only for figures written with
    decimals and at most 0.5 % apart: "1.5 million" is not accepted for 1,520,000, and
    trailing zeros count as written ("300" never matches 317)."""
    if claim.decimals == 0 or claim.approx or source.approx or not source.value:
        return False
    # one step of the claim's last written digit, in base units
    step = claim.precision * 2 if claim.precision else 0.0
    rel = abs(claim.value - source.value) / abs(source.value)
    return abs(claim.value - source.value) <= step / 2 + 1e-12 and rel <= 0.005


def supported(claim_qs: list[Quantity], source_qs: list[Quantity]) -> tuple[bool, list[str]]:
    """Every claim quantity has a matching source quantity."""
    problems = []
    for cq in claim_qs:
        reasons = []
        for sq in source_qs:
            ok, why = matches(cq, sq)
            if ok:
                break
            reasons.append(why)
        else:
            problems.append(reasons[0] if reasons and _same_kind(cq, source_qs) else
                            f"{cq.raw}: not in source")
    return not problems, problems


def _same_kind(cq: Quantity, sqs: list[Quantity]) -> bool:
    return any(sq.kind == cq.kind and sq.unit == cq.unit for sq in sqs)


def conflicting(claim_qs: list[Quantity], source_qs: list[Quantity]) -> list[str]:
    """Claim quantities the source states differently. Only a one-to-one case counts: the
    claim and the passage each state exactly one figure of that kind and unit, and they
    differ ("1889" vs "1898", "$5 million" vs "$7 million"). In lists ("78% nitrogen, 21%
    oxygen, 0.9% argon") a value missing from the source is unsupported, not contradicted:
    it may belong to another item."""
    out = []
    for cq in claim_qs:
        if cq.kind in ("year", "number"):
            continue
        group = (cq.kind, cq.unit, cq.currency)
        mine = [q for q in claim_qs if (q.kind, q.unit, q.currency) == group]
        same = [sq for sq in source_qs if (sq.kind, sq.unit, sq.currency) == group]
        if len(mine) == 1 and len(same) == 1 and not matches(cq, same[0])[0]:
            out.append(f"source says {same[0].raw}, claim says {cq.raw}")
    return out


def key(q: Quantity) -> str:
    """Comparable identity of a quantity (for 'numbers no claim covers')."""
    return f"{q.kind}:{q.unit}:{q.currency}:{q.value:.6g}"


def keys(text: str) -> set[str]:
    return {key(q) for q in parse(text)}
