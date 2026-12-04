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
    tops = [_content(x) for _s, x in keys[:2]]
    names = {n.split()[-1] for _s, x in keys[:2] for n in _PERSON.findall(x)}

    def score(x: str) -> float:
        w = _content(x)
        return max((len(w & t) / max(4, len(w)) for t in tops), default=0) + \
            0.5 * any(n in x for n in names)
    return max(sents, key=score, default="")


# ------------------------------------------------------------------ facts
_JUNK = re.compile(r"cookie|subscrib|newsletter|click here|sign up|log ?in|©|http|www\.|copyright|"
                   r"privacy|all rights|share this|read more|see also|main article|\bISBN\b|"
                   r"advertis(?:e|ing)ment|retrieved|\{|\}|javascript|\bjpg\b|\bdoi\b|\bpp\.|"
                   r"journal of|\bvol\.|\(in (?:press|preparation)|\d \(\d+\):|"
                   r"this (?:article|chapter|page|section)", re.I)
# somebody who acts: a company, a lab, a team (for WHO questions without a person's name)
_ACTOR = re.compile(r"\b(?:[A-Z]{2,}|[A-Z][a-z]+)(?:'s|’s)? (?:engineers?|team|lab(?:oratory)?|"
                    r"researchers?|scientists?|company|group|university|institute|architects?)\b")
_YEAR = re.compile(r"\b(?:1\d{3}|20\d\d)s?\b")
_LOOSE = re.compile(r"^(?:this|these|those|it|its|they|their|he|she|his|her|such|however|but|and|"
                    r"also|in addition|moreover|for example|as a result|there (?:is|are))\b", re.I)

# What each part of a long video is about, for each kind of question: (role, words of its facts)
PLANS: dict[str, list[tuple[str, str]]] = {
    "WHO": [
        ("the answer: who it was, where and when", r""),
        ("the problem before them, and why somebody had to solve it",
         r"before|problem|need|slow|difficult|until|earlier|previous|lack|expensive"),
        ("the people: where they came from and what they had done before",
         r"born|teacher|joined|hired|career|studied|worked|engineer|professor|degree|young"),
        ("how they did it: the steps, the ideas they tried and what went wrong",
         r"test|tried|design|prototype|built|experiment|attempt|fail|method|developed|team"),
        ("other people and organisations who took part or competed",
         r"also|another|compet|rival|later|compan|introduc|founded|improv|contribut|group"),
        ("what their work made possible", r"result|led to|today|became|award|legacy|influenc|used"),
    ],
    "WHAT": [
        ("the answer: what it is, in plain words", r""),
        ("where the idea comes from", r"first|origin|introduc|coined|histor|began|develop|named"),
        ("how it works, part by part", r"work|when|each|mechan|process|consist|part|function|rule"),
        ("concrete examples", r"example|such as|for instance|like|case|includ"),
        ("its limits, problems or what people get wrong",
         r"problem|limit|however|but|not|criti|difficult|risk|fail|although"),
        ("why it matters", r"import|because|allow|help|benefit|used|effect|result"),
    ],
    "WHERE": [
        ("the answer: the place or places", r""),
        ("what the place was like, and why there",
         r"because|near|climate|region|city|locat|site"),
        ("the people and events there",
         r"founded|team|led|built|discover|work|lived|group"),
        ("how it spread or reached other places",
         r"spread|later|move|introduc|across|export|reach"),
        ("other places worth comparing", r"also|another|similar|other|while|compar|differ"),
        ("the place today", r"today|now|still|remain|current|visit|modern|preserv"),
    ],
    "WHEN": [
        ("the answer: the date or period", r""), ("before it: the first signs", r""),
        ("the beginning, step by step", r""), ("the turning points", r""),
        ("what happened next", r""), ("up to today", r""),
    ],
    "WHY": [
        ("the answer: the main reason", r""),
        ("the background needed to understand it", r"is a|are|known|defin|histor|first|consist"),
        ("the first reason in detail: how it works", r"because|caus|due to|mechan|process|lead"),
        ("a second reason with real examples", r"example|such as|also|another|case|for instance"),
        ("the other side: limits, costs and exceptions",
         r"however|but|although|risk|problem|cost|fail|not|limit|only"),
        ("the consequences", r"result|effect|consequen|therefore|impact|today|allow|means"),
    ],
}


def same(a: set[str], b: set[str], share: float = 0.6) -> bool:
    """Two sentences say the same thing: most of the shorter one's content words are shared."""
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= share


def facts(texts: dict[str, tuple[str, str]], question: str, want: int = 52,
          loose: bool = False) -> list[tuple[str, str]]:
    """(source id, sentence) for the script, best first, each thing once. ``texts``: source id →
    (title, full text). Sentences must concern the question's subject and the kind of answer it
    asks for; only when there are too few, other sentences about the subject."""
    w = kind(question)
    terms = {_stem(t) for t in topic_terms(question)}
    if not terms and texts:  # 'What does "OK" actually mean?': the first source's title
        title = next(iter(texts.values()))[0]
        terms = {_stem(x) for x in re.findall(r"[a-z0-9]+", title.lower().split("(")[0])}
    scored: list[tuple[float, bool, int, str, str, set[str]]] = []
    spare: list[tuple[float, bool, int, str, str, set[str]]] = []
    for sid, (title, text) in texts.items():
        t_words = {_stem(x) for x in re.findall(r"[a-z0-9]+", title.lower())}
        about = len(t_words & terms) / max(1, len(terms))
        clean = re.sub(r"\bet al\.", "and colleagues", text[:90_000])
        sents = []
        person = ""
        for line in re.split(r"\n+|={2,}[^=\n]{1,80}={2,}", clean):  # headings end a paragraph
            for x in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", " ".join(line.split())):
                # "He led …" → "Johnson led …": the person named last in this paragraph
                if person and re.match(r"(?:He|She)\b", x):
                    x = re.sub(r"^(?:He|She)\b", person, x)
                elif person and re.match(r"(?:His|Her)\b", x):
                    x = re.sub(r"^(?:His|Her)\b", f"{person}'s", x)
                named = _PERSON.findall(f". {x}" if x else x)
                if named:
                    person = named[-1].split()[-1]
                sents.append(x)
            person = "" if len(line) < 40 else person
        for i, x in enumerate(sents):
            x = re.sub(r"\s*\[[^\]]{1,20}\]", "", x).strip()
            n = len(x.split())
            if not 7 <= n <= 46 or x.endswith("?") or _JUNK.search(x) or _LOOSE.match(x) or \
                    not x.endswith((".", "!", "”", '"')) or x.count("(") > 2:
                continue
            words = {_stem(y) for y in re.findall(r"[a-z0-9]+", x.lower())}
            hits = len(words & terms)
            cues = min(3, len(re.findall(_CUE[w], x, re.I)))
            people = min(2, len(_PERSON.findall(x))) if w == "WHO" else 0
            if not hits and about < 0.5:
                continue
            share = hits / max(1, len(terms))
            score = 2.2 * share + 1.1 * cues + 1.2 * people + about - 0.002 * i
            fits = cues > 0 and (hits > 0 or people > 0 or about >= 0.5)
            if w == "WHO":  # somebody must act in it
                fits = fits and bool(people or _ACTOR.search(x))
                if not fits and not (_YEAR.search(x) and (cues or _ACTOR.search(x) or about > 0.5)):
                    spare.append((score, False, i, sid, x, _content(x) - terms))
                    continue  # how the thing works today is another question
            elif w == "WHEN":
                fits = fits and bool(_YEAR.search(x) or re.search(
                    r"centur|\b(?:week|month|year|age|stage|phase|period|era|decade)s?\b", x,
                    re.I))
            scored.append((score, fits, i, sid, x, _content(x) - terms))
    scored.sort(key=lambda f: (not f[1], -f[0]))
    spare.sort(key=lambda f: -f[0])
    scored += spare if loose else spare[:max(0, 30 - len(scored))]  # when there is too little
    out: list[tuple[str, str]] = []
    taken: list[set[str]] = []
    for _score, fits, _i, sid, x, words in scored:
        if len(out) >= want or not fits and not loose and len(out) >= want * 0.75:
            break
        if any(same(words, t) for t in taken):
            continue
        taken.append(words)
        out.append((sid, x))
    return out


def plan(found: list[tuple[str, str]], question: str, per: int = 10
         ) -> list[tuple[str, list[str]]]:
    """The parts of a long video: (role, its own facts). A fact belongs to one part only."""
    w = kind(question)
    parts = PLANS[w]
    xs = [x for _s, x in found]
    n = max(3, min(len(parts), round(len(xs) / 5) or 3))
    parts = [*parts[:n - 1], parts[-1]]
    groups: list[list[str]] = [[] for _ in parts]
    groups[0] = xs[:5]
    rest = xs[5:]
    if w == "WHEN":
        def year(x: str) -> int:
            m = re.search(r"\b(1\d{3}|20\d\d)\b", x)
            return int(m.group(1)) if m else 0
        dated = sorted((x for x in rest if year(x)), key=year)
        rest = dated + [x for x in rest if not year(x)]
        size = max(1, -(-len(rest) // (len(parts) - 1)))
        for k in range(1, len(parts)):
            groups[k] = rest[(k - 1) * size:k * size][:per + 1]
    else:
        for x in rest:  # each fact to the part whose words it uses, while there is room
            order = sorted(range(1, len(parts)), key=lambda k, x=x: (
                -len(re.findall(parts[k][1], x, re.I)) if parts[k][1] else 0, len(groups[k])))
            for k in order:
                if len(groups[k]) < per:
                    groups[k].append(x)
                    break
    for g in groups[1:]:  # a story in time order (undated facts keep their place at the end)
        g.sort(key=lambda x: int(m.group(1)) if (
            m := re.search(r"\b(1\d{3}|20\d\d)", x)) else 9999)
    return [(role, g) for (role, _rx), g in zip(parts, groups, strict=True) if g]
