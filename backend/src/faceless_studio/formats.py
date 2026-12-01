"""Video formats: "why" explainer, "ranked" countdown (#5 → #1) and "facts" list.

The format changes what the script writer is asked for and adds an on-screen badge to
each item ("#5", "FACT 1"); everything else (research rules, length, pictures) is shared.
"""

from __future__ import annotations

import re

FORMATS = {
    "why": "Explainer (who / what / where / when / why)",
    "ranked": "Ranked countdown (#5 → #1)",
    "facts": "5 surprising facts",
}

PROSE_NOTES = {
    "why": "",
    "ranked": (
        "FORMAT: a countdown of exactly 5 items, ranked by the criterion in the topic. "
        "Paragraph 1: a one- or two-sentence hook. Paragraphs 2 to 6: the five items from "
        "fifth to first, each paragraph starting exactly with 'Number five:', 'Number four:', "
        "'Number three:', 'Number two:', 'Number one:', then what the item is and a one-line "
        "reason for its place. Last paragraph: one sentence of payoff. Every item and every "
        "fact about it must come from the research. The ORDER is the channel's own editorial "
        "judgement, so comparison data is NOT needed: say once that it is your ranking, and "
        "never claim measurements the research does not report. Look through every source "
        "for items; answer INSUFFICIENT RESEARCH only if the research describes fewer than "
        "five distinct items."),
    "facts": (
        "FORMAT: the 5 most surprising facts about the topic that the research states. "
        "Paragraph 1: a one- or two-sentence hook. Paragraphs 2 to 6: one fact each, each "
        "paragraph starting exactly with 'Fact one:', 'Fact two:', 'Fact three:', 'Fact "
        "four:', 'Fact five:', then why it is true or why it matters. Last paragraph: one "
        "sentence of payoff. Use only facts written in the research (no myths, no outside "
        "trivia). A long encyclopedia excerpt usually holds many facts: look through every "
        "source, and answer INSUFFICIENT RESEARCH only if the research states fewer than "
        "five distinct facts about the topic."),
}

_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_RANK = re.compile(r"^\W*(?:number|no\.?|#)\s*(one|two|three|four|five|[1-5])\b", re.I)
_FACT = re.compile(r"^\W*fact\s*(?:number\s*|no\.?\s*|#)?(one|two|three|four|five|[1-5])\b",
                   re.I)


_MARK = {"ranked": r"(?:Number|No\.?|#)\s*(?:one|two|three|four|five|[1-5])\s*:",
         "facts": r"Fact\s*(?:number\s*)?(?:one|two|three|four|five|[1-5])\s*:"}


def split_items(paragraphs: list[str], fmt: str) -> list[str]:
    """Start a new paragraph at every item marker ("Number four:", "Fact two:"), so items
    the writer ran together still get their own badge."""
    rx = _MARK.get(fmt)
    if not rx:
        return paragraphs
    out = []
    for p in paragraphs:
        parts = re.split(rf"\s+(?={rx})", p.strip(), flags=re.I)
        out += [x.strip() for x in parts if x.strip()]
    return out


def prose_note(fmt: str) -> str:
    return PROSE_NOTES.get(fmt, "")


def paragraph_badges(paragraphs: list[str], fmt: str) -> list[str]:
    """On-screen badge for each paragraph: "#5".."#1" (ranked), "FACT 1".."FACT 5"
    (facts); "" for the hook, the payoff and the "why" format."""
    rx = {"ranked": _RANK, "facts": _FACT}.get(fmt)
    out = []
    for p in paragraphs:
        m = rx.match(p) if rx else None
        if not m:
            out.append("")
            continue
        n = _NUM.get(m.group(1).lower()) or int(m.group(1))
        out.append(f"#{n}" if fmt == "ranked" else f"FACT {n}")
    return out
