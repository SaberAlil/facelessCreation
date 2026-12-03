"""How the narration is said. The script, captions and on-screen text keep their spelling
("World War II"); only the text given to the voice changes ("World War Two"). Roman numerals,
number ranges, units and abbreviations are written out, because a voice reads "II" as
letters. Nothing is guessed: a numeral is only read as a number where the words around it say
so ("Henry V" but not "vitamin V")."""

from __future__ import annotations

import re

_ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
         "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
         "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth",
        "nine": "ninth", "twelve": "twelfth"}


def words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return _TENS[n // 10] + (f"-{_ONES[n % 10]}" if n % 10 else "")


def ordinal(n: int) -> str:
    head, _, last = words(n).rpartition("-")
    last = _ORD.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th")
    return f"{head}-{last}" if head else last


_ROMAN = re.compile(r"M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})")


def roman(s: str) -> int:
    """Value of a Roman numeral, 0 when it is not one ("DIM", "IIII")."""
    if not s or not _ROMAN.fullmatch(s):
        return 0
    val = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    for a, b in zip(s, [*s[1:], ""], strict=True):
        total += -val[a] if b and val[b] > val[a] else val[a]
    return total


# rulers and popes: "Elizabeth II" → "Elizabeth the Second"
_RULER_WORDS = (
    "elizabeth henry louis george charles james william edward richard philip felipe ferdinand "
    "frederick friedrich napoleon nicholas alexander catherine peter paul pius leo benedict "
    "innocent urban gregory clement julius boniface sixtus john ramesses ramses rameses thutmose "
    "amenhotep amenemhat ptolemy cleopatra darius xerxes cyrus artaxerxes antiochus seleucus "
    "mithridates mehmed selim suleiman murad mahmud hamid bayezid osman otto konrad wilhelm "
    "joseph leopold emmanuel umberto alfonso carlos juan isabella mary margaret haakon harald "
    "olaf olav gustav christian rama theodosius constantine justinian valentinian leopold "
    "baldwin robert david stephen harold ivan sancho pedro casimir sigismund shapur "
    "seti pepi mentuhotep senusret tudor franz francis matthias rudolf maximilian ludwig "
    "albert abdulhamid adrian hadrian callixtus celestine eugene honorius martin sergius "
    "stephen victor sylvester theodore tiglath ashurnasirpal shalmaneser nebuchadnezzar "
    "sargon jahangir akbar kamehameha menelik tewodros mohammed muhammad hassan abdullah")
_RULERS = set(_RULER_WORDS.split())
# things with numbers: "World War II" → "World War Two"
_NUMBERED_WORDS = (
    "war type chapter part phase act volume vol book article section title amendment schedule "
    "apollo gemini saturn soyuz sputnik voyager explorer luna ranger surveyor skylab salyut "
    "class mark level stage grade group model bowl olympiad factor vatican fantasy episode "
    "figure table appendix scene canto psalm sonata symphony concerto opus protocol tier zone "
    "dynasty crusade legion tower block generation version series photosystem complex "
    "angiotensin interleukin nerve schedule category annex region district division corps "
    "column row step round game rocky rambo")
_NUMBERED = set(_NUMBERED_WORDS.split())
_NUM = r"[IVXLCDM]+"


def _numerals(text: str) -> str:
    def century(m: re.Match) -> str:
        n = roman(m.group(1))
        return f"{ordinal(n)} {m.group(2)}" if 0 < n < 40 else m.group(0)
    text = re.sub(rf"\b({_NUM})(\s*[-–]\s*|\s+(?:to|and)\s+)(?={_NUM}\s+centur)", lambda m: (
        f"{ordinal(roman(m.group(1)))} {m.group(2).strip(' -–') or 'to'} "
        if 0 < roman(m.group(1)) < 40 else m.group(0)), text)
    text = re.sub(rf"\b({_NUM})(?:th|e)?\s+(century|centuries)\b", century, text)

    def one(m: re.Match) -> str:
        num, poss = m.group(1), m.group(2) or ""
        n = roman(num)
        if not n or n > 99:
            return m.group(0)
        prev = m.string[:m.start()].split()[-2:]
        last = re.sub(r"[^A-Za-z]", "", prev[-1]).lower() if prev else ""
        small = not set(num) - set("IVX")
        if last in _NUMBERED:
            return f"{words(n).title() if prev[-1][:1].isupper() else words(n)}{poss}"
        if not small:
            return m.group(0)
        if last in _RULERS and prev[-1][:1].isupper() and not prev[-1].endswith((",", ".")):
            return f"the {ordinal(n).title()}{poss}"
        if len(num) == 1 or num in ("IV", "XX", "XXX", "VI", "XI", "IX", "XIX", "XV", "XVI"):
            # "I", "an IV drip", "XX chromosomes": only where the word before decides
            return m.group(0) if not (prev and prev[-1][:1].isupper() and len(num) > 1
                                      and num not in ("IV", "XX", "XXX")) \
                else f"{words(n).title()}{poss}"
        # "John D. Rockefeller III": two capitalised words make a person's name
        if len(prev) >= 2 and all(p[:1].isupper() for p in prev[-2:]) and \
                num in ("II", "III") and not any(
                    re.sub(r"\W", "", p).lower() in _NUMBERED for p in prev[-2:]):
            return f"the {ordinal(n).title()}{poss}"
        return f"{words(n)}{poss}"
    return re.sub(rf"(?<![\w.'’-])({_NUM})\b(?![-.]?\w)(['’]s)?", one, text)


_UNITS = [(r"km²|km2|sq\.? km", "square kilometers"), (r"m²|m2", "square meters"),
          (r"km³", "cubic kilometers"), (r"m³", "cubic meters"),
          (r"km/h|kph", "kilometers per hour"), (r"m/s", "meters per second"),
          (r"mph", "miles per hour"), (r"°\s?C", "degrees Celsius"),
          (r"°\s?F", "degrees Fahrenheit"), (r"km", "kilometers"), (r"cm", "centimeters"),
          (r"mm", "millimeters"), (r"kg", "kilograms"), (r"ft", "feet"), (r"lbs?", "pounds"),
          (r"GB", "gigabytes"), (r"MB", "megabytes"), (r"TB", "terabytes"), (r"KB|kB", "kilobytes"),
          (r"GHz", "gigahertz"), (r"MHz", "megahertz"), (r"kWh", "kilowatt hours"),
          (r"MW", "megawatts"), (r"kW", "kilowatts")]
_ABBR = [(r"\bvs\.?(?=\s)", "versus"), (r"\be\.g\.,?", "for example,"), (r"\bi\.e\.,?", "that is,"),
         (r"\bc\.\s?(?=\d)|\bca\.\s?(?=\d)", "around "), (r"\betc\.", "and so on"),
         (r"\bapprox\.", "approximately"), (r"\bNo\.\s(?=\d)", "number "), (r"\s&\s", " and "),
         (r"\bSt\.\s(?=[A-Z])", "Saint "), (r"\bMt\.\s(?=[A-Z])", "Mount ")]


def spoken(text: str) -> str:
    """The narration as the voice should read it."""
    t = _numerals(text)
    for rx, rep in _ABBR:
        t = re.sub(rx, rep, t)
    for rx, rep in _UNITS:
        t = re.sub(rf"(?<=\d)[\s ]?(?:{rx})(?![\w²³/])",
                   f" {rep}", t)
    # "40–75%" → "40 to 75%"; years and other ranges too, not phone numbers or "Type-2"
    t = re.sub(r"(?<![\w.-])(\d[\d,.]*)\s?[–—-]\s?(\d[\d,.]*)(?=\s?%|\s|[,.;:)?!]|$)(?!-)",
               r"\1 to \2", t)
    t = re.sub(r"(?<=\d)\s?%", " percent", t)
    t = re.sub(r"~\s?(?=\d)", "about ", t)
    t = re.sub(r"\s?[—–]\s?", ", ", t)  # a dash is a pause
    return " ".join(t.split())
