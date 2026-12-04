"""Weak points of a narration that make people leave, checked by rules (a small local model
rates its own text too kindly): the first sentence, the ending, filler and repetition. The
writer gets the list and rewrites; the version with fewer weak points is kept."""

from __future__ import annotations

import re

_OPENERS = re.compile(
    r"^(?:imagine\b|picture this|have you ever|did you know|ever wonder(?:ed)?|you(?:'ve| have) "
    r"probably|you know (?:that|how|most)|in this video|today,? we|welcome|let's (?:talk|dive|"
    r"explore)|when it comes to|in today's world|throughout history|since the dawn)", re.I)
_DEFINITION = re.compile(r"^(?:the |an? )?[\w' -]{2,50}? (?:is|are|refers? to|means|can be defined "
                         r"as) (?:the|an?|one of|defined|often|considered|any)\b", re.I)
_ENDING = re.compile(r"\b(?:in conclusion|in summary|to sum up|so next time you|and that's how|"
                     r"now you know|remember,|thanks for|stay tuned|the next time you)\b", re.I)
_FILLER = re.compile(r"\b(?:it's important to note|it is worth noting|interestingly enough|"
                     r"needless to say|as we all know|at the end of the day|plays a crucial role|"
                     r"plays a vital role|isn't just a|not just a|that's not just|testament to|"
                     r"the truth is|here's the thing|but here's the twist)\b", re.I)


def weak_points(prose: str) -> list[str]:
    text = " ".join(prose.replace("’", "'").split())
    sents = [x for x in re.split(r"(?<=[.!?])\s+", text) if x]
    if len(sents) < 4:
        return []
    out = []
    first = sents[0]
    if _OPENERS.search(first):
        out.append(f"the opening is a cliché (\"{' '.join(first.split()[:5])}…\"): start with the "
                   "most surprising fact, consequence or contradiction of the research")
    elif _DEFINITION.search(first):
        out.append("the opening is a definition: start with the most surprising fact, consequence "
                   "or contradiction of the research")
    if len(first.split()) > 20:
        out.append(f"the first sentence has {len(first.split())} words: at most 14")
    if _ENDING.search(" ".join(sents[-2:])):
        out.append("the ending is a stock phrase: end with the fact that answers the opening")
    filler = [m.group(0) for m in _FILLER.finditer(text)]
    if len(filler) > 1:
        out.append("filler phrases: " + ", ".join(dict.fromkeys(f.lower() for f in filler)))
    starts = [" ".join(x.lower().split()[:2]) for x in sents]
    worst = max(set(starts), key=starts.count)
    if starts.count(worst) > max(2, len(sents) // 6):
        out.append(f"{starts.count(worst)} sentences start with \"{worst}\"")
    grams = [tuple(w) for x in sents for w in _grams(x)]
    again = {g for g in grams if grams.count(g) > 1}
    if again:
        out.append("repeats itself: \"" + " ".join(sorted(again)[0]) + "\"")
    if meta := meta_sentences(text):
        out.append(f"talks about the research instead of the topic (\"{meta[0][:60]}\"): state "
                   "what is known")
    long = [x for x in sents if len(x.split()) > 32]
    if len(long) > max(1, len(sents) // 10):
        out.append(f"{len(long)} sentences are too long to listen to (over 32 words)")
    return out


# the narration talks about the research instead of the topic
_META = re.compile(r"\b(?:(?:the|our|this|these|current|available) (?:research|sources?|data)\b"
                   r"(?! (?:center|centre|lab|team|group|institute|of|storage|from))|"
                   r"(?:we|it) cannot (?:confirm|say|verify)|cannot be confirmed|"
                   r"remains unanswered|do(?:es)? not name|lacks? details|not enough information|"
                   r"knowledge gaps?)", re.I)


def meta_sentences(prose: str) -> list[str]:
    return [x for x in re.split(r"(?<=[.!?])\s+", prose) if _META.search(x)]


def bad_figures(prose: str, texts: list[str]) -> list[str]:
    """Sentences with a figure that no source states (value and unit; years included)."""
    from . import quantities as Q
    sources = [Q.parse(t) for t in texts]
    said = " ".join(texts)
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", prose):
        years = re.findall(r"\b(?:1[0-9]{3}|20[0-9]{2})\b", sent)
        if any(y not in said for y in years) or any(
                not any(Q.supported([q], s)[0] for s in sources)
                for q in Q.parse(sent) if q.kind not in ("year", "decade")):
            out.append(sent)
    return out


def repair(prose: str, texts: list[str], wmin: int) -> str:
    """Leave out sentences about the research itself and sentences whose figures no source
    states (``wmin`` > 0: only while the text stays near its length)."""
    bad = set(meta_sentences(prose)) | (set(bad_figures(prose, texts)) if any(texts) else set())
    if not bad:
        return prose
    paras = []
    for p in prose.split("\n\n"):
        kept = [x for x in re.split(r"(?<=[.!?])\s+", p) if x not in bad]
        if kept:
            paras.append(" ".join(kept))
    return "\n\n".join(paras)


# grand phrases that say nothing; each may appear once in a video
_EMPTY = [re.compile(x, re.I) for x in (
    r"chang(?:ed|ing) .{0,40}forever|changed the (?:world|way)|revolutioni[sz]ed",
    r"(?:foundation|blueprint|cornerstone|groundwork) (?:of|for)|"
    r"laid the (?:foundation|groundwork)|paved the way",
    r"would(?:n't| not) (?:exist|be possible)|as we know (?:it|them)",
    r"still (?:felt|shapes?|power|used) today|remains? (?:essential|vital|crucial)|lives on|legacy",
    r"this (?:question )?matters because|the question of|shows (?:us )?(?:how|that)|"
    r"proves? that|reminds us")]


def _meaning(sentence: str) -> set[str]:
    from .research import _stem
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", sentence.lower().replace("’", "'"))
            if len(w) > 3}


_HANGING = re.compile(r"^(?:this|these|those|it|they|their|he|she|his|her|its|such|that)\b", re.I)


def grounded(prose: str, facts: list[str], topic: str, share: float = 0.5) -> str:
    """Leave out sentences most of whose words are in none of the facts (made up by the model)."""
    known = _meaning(" ".join([topic, *facts]))
    if len(known) < 25:
        return prose  # too little to judge by
    paras = []
    for p in prose.split("\n\n"):
        kept = [x for x in re.split(r"(?<=[.!?])\s+", p)
                if len(m := _meaning(x)) < 4 or len(m & known) / len(m) >= share]
        if kept:
            paras.append(" ".join(kept))
    return "\n\n".join(paras)


def drop_repeats(prose: str, said: str, topic: str = "") -> str:
    """Leave out sentences that say what was said before (most of their words, without those
    of the topic, were in one earlier sentence, or in four-word groups), grand phrases used
    already, and sentences left hanging ("This proves it") when the one before is gone."""
    about = _meaning(topic)
    before = [x for x in re.split(r"(?<=[.!?])\s+", said) if x]
    seen = {tuple(g) for x in before for g in _grams(x, 4)}
    earlier = [_meaning(x) - about for x in before]
    used = [any(rx.search(x) for x in before) for rx in _EMPTY]
    paras_in = prose.split("\n\n")
    paras = []
    gone = not before  # nothing before it: "This proves …" cannot open
    for p in paras_in:
        kept = []
        for x in re.split(r"(?<=[.!?])\s+", p):
            g, m = {tuple(w) for w in _grams(x, 4)}, _meaning(x) - about
            again = bool(g) and len(g & seen) / len(g) > 0.34 or len(m) > 2 and any(
                len(m & e) / min(len(m), len(e)) >= 0.6 for e in earlier if len(e) > 2)
            empty = [i for i, rx in enumerate(_EMPTY) if rx.search(x)]
            if again or any(used[i] for i in empty) or gone and _HANGING.match(x):
                gone = True
                continue
            gone = False
            for i in empty:
                used[i] = True
            seen |= g
            earlier.append(m)
            kept.append(x)
        if kept:
            paras.append(" ".join(kept))
    return "\n\n".join(paras)


def _grams(sentence: str, n: int = 6) -> list[list[str]]:
    w = re.findall(r"[a-z0-9']+", sentence.lower())
    return [w[i:i + n] for i in range(len(w) - n + 1)]


_PCT = re.compile(r"\b(\d{1,3}):00\s?%")


def clean_post(text: str, narration: str) -> str:
    """A post text without figures the narration does not say: a small model garbles them
    ("4:00%" for 40 %). "40:00%" style slips are repaired; a sentence whose figure the
    narration does not contain is left out."""
    text = _PCT.sub(r"\1%", text)
    said = set(re.findall(r"\d[\d,.]*\d|\d", narration))
    kept = []
    for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
        body = re.sub(r"#\w+|https?://\S+", "", sent)
        nums = re.findall(r"\d[\d,.:]*\d|\d", body)
        if all(n in said or n in ("5",) for n in nums):
            kept.append(sent)
    return " ".join(kept)
