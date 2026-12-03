"""Does the video answer its question? The sentences of the sources that answer it are found by
rule and given to the writer word for word, and the finished narration must state one of them. (A
yes/no verdict of the small local model was measured on 18 cases on 3 Dec 2026 and is not used:
it missed the Microdrive as an "answer" to "who helped develop the hard disk drive?" and
doubted good answers.)"""

from __future__ import annotations

import re

from .research import _stem, topic_terms
from .schemas import Research

# how sources answer each kind of question
_CUE = {
    "WHO": r"\b(?:invent|develop|creat|found(?:ed|er)|led\b|lead(?:er|ing)|design|engineer|team|"
           r"pioneer|propos|built|head(?:ed)?\b|discover|credited|known for)",
    "WHEN": r"\b1\d{3}\b|\b20\d\d\b|centur|\bbegan|\bbegin|\bstart|\bfirst\b|\bemerg|\bera\b|"
            r"\bweeks?\b|\byears?\b|\bmonths?\b",
    "WHERE": r"\b(?:in|at|near|from) (?:the )?[A-Z]|laborator|region|\bcity|countr|located|valley|"
             r"coast|univers",
    "WHY": r"\bbecause|reason|so that|therefore|\bcaus|due to|\blead[s ]|result|allow|enabl|"
           r"important|provid|protect|prevent|help",
    "WHAT": r"\bis (?:a|an|the)\b|\bare\b|consist|defin|means|made of|\brule|principle|known as|"
            r"include|compos",
}
_PERSON = re.compile(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-zà-ÿ]+(?: [A-Z]\.)?(?: (?:de|van|von|da|of))? "
                     r"[A-Z][a-zà-ÿ]{2,}")


def kind(question: str) -> str:
    m = re.match(r"\W*(who|what|where|when|why)\b", question, re.I)
    return m.group(1).upper() if m else "WHAT"


def key_sentences(research: Research, question: str, limit: int = 8) -> list[tuple[str, str]]:
    """(source id, sentence) most likely to answer the question, best first."""
    w = kind(question)
    terms = {_stem(t) for t in topic_terms(question)}
    seen: set[str] = set()
    out: list[tuple[float, int, str, str]] = []
    for s in research.sources:
        title = {_stem(x) for x in re.findall(r"[a-z0-9]+", s.title.lower())}
        about = len(title & terms) / max(1, len(terms))
        for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“])", s.excerpt):
            key = re.sub(r"\W+", "", x.lower())[:50]
            if not 6 <= len(x.split()) <= 55 or key in seen or x.endswith("?"):
                continue
            seen.add(key)
            words = {_stem(y) for y in re.findall(r"[a-z0-9]+", x.lower())}
            score = len(words & terms) + 1.2 * min(3, len(re.findall(_CUE[w], x, re.I)))
            if w == "WHO":
                score += 0.9 * min(2, len(_PERSON.findall(x)))
            out.append((score + about, -len(out), s.id, x))
    out.sort(reverse=True)
    return [(sid, x) for _sc, _i, sid, x in out[:limit]]


def brief(keys: list[tuple[str, str]], question: str) -> str:
    """What the writer is told about the answer."""
    if not keys:
        return ""
    names = list(dict.fromkeys(m for _s, x in keys[:5] for m in _PERSON.findall(x)))[:5] \
        if kind(question) == "WHO" else []
    return ("\n\nSentences of the research that may answer the question:\n- " +
            "\n- ".join(x for _s, x in keys) +
            "\nThe narration must answer the question itself, clearly, within its first third "
            "and again at the end: " +
            question +
            (f" Name the people ({', '.join(names)}) where the research says so."
             if names else "") +
            " A later product or a side topic is not the answer.")


def _content(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 3}


def states_answer(narration: str, keys: list[tuple[str, str]], question: str) -> bool:
    """The narration says what the answering sentences say: for WHO a person they name, for
    WHEN a date, for WHERE a place, else most words of one of them. True when the sources give
    nothing to compare with (nothing can be required then)."""
    top = [x for _s, x in keys[:5]]
    if not top:
        return True
    w = kind(question)
    said = narration.replace("’", "'")
    asked = question.lower()
    if w == "WHO":
        names = {n.split()[-1] for x in top for n in _PERSON.findall(x)
                 if n.split()[-1].lower() not in asked}
        if names:
            return any(re.search(rf"\b{re.escape(n)}\b", said) for n in names)
    if w == "WHEN":
        dates = {d for x in top for d in re.findall(r"\b(?:1\d{3}|20\d\d)s?\b|\b\d+(?:st|nd|rd|th)"
                                                    r"[- ]century|\b\d+ (?:weeks?|months?)", x)}
        if dates:
            return any(d in said for d in dates)
    if w == "WHERE":
        places = {p for x in top for p in re.findall(r"(?<=[a-z,] )[A-Z][a-zà-ÿ]{3,}", x)
                  if p.lower() not in asked}
        if places:
            return any(re.search(rf"\b{re.escape(p)}\b", said) for p in places)
    words = _content(said)
    return any(len(_content(x) & words) / max(1, len(_content(x))) >= 0.4 for x in top)


def given(narration: str, keys: list[tuple[str, str]]) -> str:
    """The sentence of the narration that comes closest to the answering sentences: shown to
    the owner next to the question."""
    sents = [x for x in re.split(r"(?<=[.!?])\s+", " ".join(narration.split()))
             if len(x.split()) > 4 and not x.endswith("?")]
    tops = [_content(x) for _s, x in keys[:4]]

    def score(x: str) -> float:
        w = _content(x)
        return max((len(w & t) / max(4, len(w)) for t in tops), default=0) + \
            0.15 * len(_PERSON.findall(x))
    return max(sents, key=score, default="")
