"""Evidence gate (5WKnow Stage B2): second sources and a claim-by-claim support check.

1. ``reference_sources``: the external references a Wikipedia article cites, kept only on
   reputable hosts (government, university, museum, science agency, DOI papers…), checked
   against robots.txt and fetched politely. Wikipedia is a lead, these are the evidence.
2. ``check_evidence``: every script claim is compared with the text of every source by a
   **word-overlap check** (all numbers and names of the claim must appear in the source,
   and most of its content words). This is lexical support, not semantic entailment: it
   can miss paraphrases (false "unsupported", the safe direction) and cannot judge
   meaning. Local model output is never counted as verification.
3. Rule: a claim is verified with support from >= 2 sources on different sites, or from
   one source the owner marked as primary ("PRIMARY:" at the start of its notes, with the
   reason). Numbers in the narration that no claim covers block the script. The gate
   fails closed: anything not verified is "insufficient" and unattended runs stop.
"""

from __future__ import annotations

import hashlib
import http.client
import re
import time
import urllib.error
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import quantities as Q
from .research import WIKI_UA, _stem, _wiki_get, fetch_any
from .schemas import Research, Script, Source
from .util import FacelessError

# Hosts treated as reputable for second sources (suffix match on the host name)
REPUTABLE_SUFFIXES = (
    ".gov", ".gov.uk", ".gov.au", ".gc.ca", ".europa.eu", ".int", ".edu", ".ac.uk",
    ".ac.jp", ".edu.au", ".mil", ".museum", "doi.org", "nature.com", "science.org",
    "sciencedirect.com", "springer.com", "wiley.com", "jstor.org", "pnas.org",
    "royalsocietypublishing.org", "cambridge.org", "oup.com", "britannica.com",
    "smithsonianmag.com", "si.edu", "nationalgeographic.com", "bbc.co.uk", "bbc.com",
    "nobelprize.org", "who.int", "un.org", "unesco.org", "worldbank.org", "imf.org",
    "oecd.org", "esa.int", "nasa.gov", "noaa.gov", "nih.gov", "cern.ch", "metmuseum.org",
    "britishmuseum.org", "loc.gov", "archives.gov", "nationalarchives.gov.uk",
)
_MULTI_SUFFIX = ("co.uk", "ac.uk", "gov.uk", "org.uk", "com.au", "edu.au", "gov.au", "ac.jp",
                 "co.jp")
_STOPWORDS = {
    "the", "a", "an", "of", "and", "or", "to", "in", "on", "for", "by", "with", "from", "at",
    "as", "is", "are", "was", "were", "be", "been", "being", "it", "its", "this", "that",
    "these", "those", "which", "who", "what", "when", "where", "why", "how", "has", "have",
    "had", "not", "but", "into", "than", "then", "there", "their", "they", "them", "can",
    "could", "would", "should", "may", "might", "also", "more", "most", "such", "about",
    "over", "after", "before", "first", "one", "only", "very", "some", "many", "much",
}


def site_of(url: str) -> str:
    """Registrable site of a URL, for independence: en.wikipedia.org → wikipedia.org,
    www.nasa.gov → nasa.gov, news.bbc.co.uk → bbc.co.uk."""
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    if host in ("doi.org", "dx.doi.org"):  # each published paper is its own source
        return "doi:" + unquote(urlparse(url).path.lstrip("/")).lower()
    parts = host.split(".")
    n = 3 if ".".join(parts[-2:]) in _MULTI_SUFFIX else 2
    return ".".join(parts[-n:]) if len(parts) >= n else host


def reputable(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if urlparse(url).scheme not in ("http", "https") or "wikipedia.org" in host or \
            "wikimedia.org" in host or "archive.org" in host:
        return False
    return any(host == s.lstrip(".") or host.endswith(s if s.startswith(".") else "." + s)
               or host == s for s in REPUTABLE_SUFFIXES)


_ROBOTS: dict[str, urllib.robotparser.RobotFileParser | None] = {}


def _read_robots(base: str, agent: str, timeout: float = 10.0
                 ) -> urllib.robotparser.RobotFileParser | None:
    """A site's robots.txt, with a time limit (RobotFileParser.read has none: one silent
    server would stop the whole queue). Same rules: 401/403 = nothing allowed, other 4xx =
    everything allowed; unreadable = None."""
    rp = urllib.robotparser.RobotFileParser(f"{base}/robots.txt")
    req = urllib.request.Request(  # noqa: S310 (http/https only: reputable())
        f"{base}/robots.txt", headers={"User-Agent": agent})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (http/https only)
            rp.parse(r.read(500_000).decode("utf-8", "replace").splitlines())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            rp.disallow_all = True
        elif 400 <= e.code < 500:
            rp.allow_all = True
        else:
            return None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    return rp


def robots_allowed(url: str, agent: str = WIKI_UA) -> bool:
    """robots.txt says we may fetch this URL (unreadable robots.txt = not allowed)."""
    u = urlparse(url)
    base = f"{u.scheme}://{u.netloc}"
    if base not in _ROBOTS:
        rp = _read_robots(base, agent)
        _ROBOTS[base] = rp
    rp = _ROBOTS[base]
    return bool(rp and rp.can_fetch(agent, url))


def wikipedia_references(title: str, limit: int = 60) -> list[str]:
    """External links (mostly the cited references) of an English Wikipedia article."""
    data = _wiki_get({"action": "query", "prop": "extlinks", "titles": title,
                      "ellimit": limit, "redirects": 1, "format": "json"}, 20)
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    return [x.get("*") or x.get("url", "") for x in page.get("extlinks", [])]


def names_subject(title: str, text: str) -> bool:
    """The text uses at least one of the article title's own words."""
    bare = re.sub(r"\([^)]*\)", "", title).lower()
    words = [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", bare)
             if len(w) > 3 and w not in ("history", "list")]
    return not words or any(w in text.lower() for w in words)


def reference_sources(research: Research, topic: str, max_new: int = 3,
                      max_chars: int = 4000, fetch=fetch_any, refs=wikipedia_references,
                      allowed=robots_allowed, pause_s: float = 1.0) -> tuple[list[Source],
                                                                             list[str]]:
    """Second sources from the references of the research's Wikipedia articles."""
    log: list[str] = []
    have = {site_of(str(s.url)) for s in research.sources if s.url}
    out: list[Source] = []
    n = 0
    for s in research.sources:
        if len(out) >= max_new or not s.url or "wikipedia.org" not in str(s.url):
            continue
        title = s.title.removesuffix(" (Wikipedia)")
        try:
            links = [u for u in refs(title) if reputable(u)]
        except (FacelessError, OSError) as e:
            log.append(f"references of {title}: {e}")
            continue
        def read(url: str) -> Source | Exception | None:
            try:
                if not allowed(url):
                    return None
                return fetch(url, "E0", topic=topic, max_chars=max_chars)
            except Exception as e:  # noqa: BLE001 (network/site errors: try the next one)
                return e

        def side_by_side(links: list[str] = links):
            """(url, page) in order: up to four different sites are read at the same time; a
            site that gave nothing may be tried again with its next link."""
            left = list(links)
            while left and len(out) < max_new:
                batch: list[str] = []
                for u in left:
                    if site_of(u) not in have | {site_of(b) for b in batch}:
                        batch.append(u)
                    if len(batch) == 4:
                        break
                if not batch:
                    return
                left = [u for u in left if u not in batch]
                with ThreadPoolExecutor(4) as pool:
                    yield from zip(batch, list(pool.map(read, batch)), strict=True)
                time.sleep(pause_s)

        for url, got in side_by_side():
            if len(out) >= max_new:
                break
            if got is None:
                log.append(f"robots.txt disallows {url}")
                continue
            n += 1
            if isinstance(got, Exception):
                log.append(f"{url}: {got}")
                continue
            sid = f"E{len(out) + 1}"
            src = got.model_copy(update={"id": sid})
            if len(src.excerpt) < 500:  # landing pages, paywalls, abstracts only
                log.append(f"{url}: too little text")
                continue
            # a page that never names its subject was moved or redirected (a NASA link that
            # now opens the news page); papers keep their own title and abstract
            if not re.search(r"(^|\.)doi\.org$", urlparse(url).hostname or "") and \
                    not names_subject(title, f"{src.title} {src.excerpt}"):
                log.append(f"{url}: does not mention {title}")
                continue
            src.notes = f"Cited by {s.title}; fetched automatically on {date.today()}."
            out.append(src)
            have.add(site_of(url))
            log.append(f"{sid}: {url}")
    log.append(f"{len(out)} second source(s) from {n} attempt(s)")
    return out, log


MAX_TEXT = 300_000


def source_text(src: Source, cache_dir: Path) -> str:
    """The full text of a source for the evidence check (the research excerpt is only the
    part shown to the script writer). Cached per URL; falls back to the excerpt."""
    if not src.url:
        return src.excerpt
    url = str(src.url)
    f = cache_dir / "source_text" / f"{hashlib.sha256(url.encode()).hexdigest()[:24]}.txt"
    if f.is_file():
        return f.read_text(encoding="utf-8")
    host = (urlparse(url).hostname or "").lower()
    try:
        if host.endswith("wikipedia.org") and "/wiki/" in url:
            title = unquote(urlparse(url).path.split("/wiki/", 1)[-1]).replace("_", " ")
            data = _wiki_get({"action": "query", "prop": "extracts", "explaintext": 1,
                              "redirects": 1, "format": "json", "titles": title}, 30)
            page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
            text = page.get("extract") or ""
        elif host in ("doi.org", "dx.doi.org"):
            text = src.excerpt  # Crossref metadata/abstract is all we may read
        else:
            from .research import page_paragraphs
            text = "\n".join(page_paragraphs(url))
    except Exception:  # noqa: BLE001 (offline / blocked: use what research kept)
        return src.excerpt
    text = (text or src.excerpt)[:MAX_TEXT]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    return text


def _numbers(text: str) -> set[str]:
    """Comparable quantities (value, kind, unit, currency): "3.14" ≠ "314", "10%" ≠ "10"."""
    return Q.keys(text)


_NEG = re.compile(r"\b(not|no|never|none|neither|nor|without|cannot|can't|isn't|wasn't|"
                  r"aren't|weren't|didn't|doesn't|don't|hasn't|haven't|hadn't|won't|"
                  r"wouldn't|couldn't|shouldn't|nobody|nothing|nowhere)\b", re.I)
_CAUSAL = re.compile(r"\b(because|cause[sd]?|causing|due to|leads? to|led to|results? in|"
                     r"resulted in|responsible for|thanks to|so that|therefore|triggers?|"
                     r"triggered|produces?|produced|makes?|made)\b", re.I)
_CORREL = re.compile(r"\b(linked (?:to|with)|associated with|correlat\w+|tied to|"
                     r"connected (?:to|with)|related to)\b", re.I)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 3]


def _names(text: str) -> set[str]:
    """Capitalised words not at the start of a sentence (names, places, organisations)."""
    out = set()
    for sent in re.split(r"(?<=[.!?])\s+", text):
        words = re.findall(r"[A-Za-z][A-Za-z'-]+", sent)
        out |= {w.lower() for w in words[1:] if w[0].isupper() and w.lower() not in _STOPWORDS}
        # "Marie Curie discovered…": a first word followed by a capitalised one is a name
        if len(words) > 1 and words[0][0].isupper() and words[1][0].isupper() and \
                words[0].lower() not in _STOPWORDS:
            out.add(words[0].lower())
    return out


def _content(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z][a-z'-]+", text.lower())
            if w not in _STOPWORDS and len(w) > 2}


def supports(claim: str, source_text: str, min_overlap: float = 0.6) -> tuple[bool, str]:
    """(ok, reason): see ``assess``. Kept for callers that only need yes/no."""
    verdict, why, _ = assess(claim, source_text, min_overlap)
    return verdict == "supports", why


def assess(claim: str, source_text: str, min_overlap: float = 0.6
           ) -> tuple[str, str, str]:
    """Structured support check of one claim against one source.

    The claim must be matched by **one passage** (1-3 consecutive sentences), not by words
    scattered over the whole document. In that passage:
      - every quantity of the claim has a matching quantity (value, sign, percent, scale,
        currency, unit, approximate/bound — see ``quantities.matches``);
      - every name (capitalised word) of the claim appears;
      - at least ``min_overlap`` of the claim's content words appear;
      - the negation is the same (a "not" on one side only is a contradiction);
      - a causal claim ("because", "led to") needs causal wording, and a source that only
        reports a correlation ("linked to", "associated with") does not support it.
    Returns (verdict, reason, passage) with verdict "supports" | "contradicts" | "none".
    This is a structured lexical check, not semantic entailment: paraphrases can be
    missed (safe direction) and the result is recorded as such for human review.
    """
    words = _content(claim)
    if not words:
        return "none", "no content words", ""
    names = _names(claim)
    cq = Q.parse(claim)
    claim_neg = len(_NEG.findall(claim)) % 2
    causal = bool(_CAUSAL.search(claim))
    sents = _sentences(source_text)
    sent_words = [_content(s) & words for s in sents]
    best: tuple[float, str] = (0.0, "")
    fails: list[str] = []
    contradiction = ""
    for i in range(len(sents)):
        for n in (1, 2, 3):
            if i + n > len(sents):
                break
            share = len(set().union(*sent_words[i:i + n])) / len(words)
            if share < min_overlap and share <= best[0]:
                continue
            passage = " ".join(sents[i:i + n])
            low = passage.lower()
            if share > best[0]:
                best = (share, passage)
            if share < min_overlap:
                continue
            if any(nm not in low for nm in names):
                fails.append("names: " + ", ".join(sorted(nm for nm in names
                                                          if nm not in low)))
                continue
            sq = Q.parse(passage)
            ok, why = Q.supported(cq, sq)
            if not ok:
                conflict = Q.conflicting(cq, sq)
                if conflict and n == 1:
                    contradiction = contradiction or f"{conflict[0]}: “{passage[:160]}”"
                fails.append("; ".join(why))
                continue
            if len(_NEG.findall(passage)) % 2 != claim_neg:
                if n == 1:
                    contradiction = contradiction or \
                        f"negation differs from the source: “{passage[:160]}”"
                continue
            if causal and not _CAUSAL.search(passage):
                fails.append("claim states a cause, source does not" +
                             (" (only a correlation)" if _CORREL.search(passage) else ""))
                continue
            return "supports", f"{share:.0%} of the claim's words in one passage", passage
    if contradiction:
        return "contradicts", contradiction, ""
    if fails:
        return "none", fails[0], best[1]
    return "none", f"no passage has {min_overlap:.0%} of the claim's words (best " \
                   f"{best[0]:.0%})", best[1]


@dataclass
class ClaimEvidence:
    claim_id: str
    text: str
    status: str  # verified | primary | single_source | conflicting | unsupported
    supported_by: list[str] = field(default_factory=list)
    sites: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    contradicted_by: list[str] = field(default_factory=list)
    passages: dict[str, str] = field(default_factory=dict)  # source id → supporting text


@dataclass
class EvidenceReport:
    status: str  # verified | insufficient
    method: str
    claims: list[ClaimEvidence]
    uncovered_numbers: list[str]
    problems: list[str]
    checked: str = field(default_factory=lambda: date.today().isoformat())
    uncovered_names: list[str] = field(default_factory=list)
    needs_human_review: bool = True  # lexical checks never replace a human fact check

    def to_dict(self) -> dict:
        return asdict(self)


METHOD = ("structured passage check against cached source text: quantities (value, sign, "
          "percent, scale, currency, unit, approximation), names, negation, causation, "
          "contradiction; lexical, not semantic entailment")


def check_evidence(script: Script, research: Research, min_sites: int = 2,
                   texts: dict[str, str] | None = None, question: str = "") -> EvidenceReport:
    """Claim-by-claim support check (see module doc and ``assess``). ``texts``: full source
    texts by source id (default: the research excerpts). Fails closed: a claim any source
    contradicts is "conflicting" and blocks until a human resolves it."""
    if texts is None:
        texts = {s.id: f"{s.title}. {s.excerpt}" for s in research.sources if s.excerpt}
    primary = {s.id for s in research.sources if s.notes.upper().startswith("PRIMARY:")}
    sites = {s.id: site_of(str(s.url)) if s.url else s.id for s in research.sources}
    unknown = {s.id for s in research.sources if s.notes.startswith("WEB:")}
    out: list[ClaimEvidence] = []
    for c in script.claims:
        ce = ClaimEvidence(c.id, c.text, "unsupported")
        for sid, text in texts.items():
            verdict, why, passage = assess(c.text, text)
            if verdict == "supports":
                ce.supported_by.append(sid)
                ce.passages[sid] = passage[:600]
            elif verdict == "contradicts":
                ce.contradicted_by.append(sid)
                ce.notes.append(f"{sid} contradicts: {why}")
            elif sid in c.source_ids:
                ce.notes.append(f"{sid}: {why}")
        ce.sites = sorted({sites.get(s, s) for s in ce.supported_by})
        # two unknown websites confirm nothing: one must be Wikipedia or a trusted site
        known = any(s not in unknown for s in ce.supported_by)
        if ce.contradicted_by:
            ce.status = "conflicting"
        elif len(ce.sites) >= min_sites and known:
            ce.status = "verified"
        elif any(s in primary for s in ce.supported_by):
            ce.status = "primary"
        elif ce.supported_by:
            ce.status = "single_source"
        out.append(ce)
    claimed = set().union(*(_numbers(c.text) for c in script.claims)) if script.claims \
        else set()
    uncovered = sorted({q.raw for q in Q.parse(script.narration)
                        if Q.key(q) not in claimed})
    claim_low = " ".join(c.text for c in script.claims).lower() + " " + question.lower() + \
        " " + script.title.lower()
    uncovered_names = sorted(n for n in _names(script.narration) if n not in claim_low)
    problems = []
    if not script.claims:
        problems.append("the script lists no claims to check")
    bad = [c for c in out if c.status not in ("verified", "primary")]
    if bad:
        problems.append(f"{len(bad)} of {len(out)} claims lack {min_sites} independent "
                        "sources: " + ", ".join(f"{c.claim_id} ({c.status})" for c in bad[:8]))
    if uncovered:
        problems.append("numbers in the narration that no claim covers: "
                        + ", ".join(uncovered[:10]))
    if uncovered_names:
        problems.append("names in the narration that no claim covers: "
                        + ", ".join(uncovered_names[:10]))
    return EvidenceReport(
        status="insufficient" if problems else "verified", method=METHOD,
        claims=out, uncovered_numbers=uncovered, problems=problems,
        uncovered_names=uncovered_names)


def likely_sources(text: str, research: Research, share: float = 0.5) -> list[str]:
    """Sources (at most two) that use most of a sentence's content words."""
    words = _content(text)
    if not words:
        return []
    scored = [(len(words & _content(f"{s.title} {s.excerpt}")) / len(words), s.id)
              for s in research.sources]
    return [sid for sc, sid in sorted(scored, reverse=True)[:2] if sc >= share]


# ------------------------------------------------- second sources for figures
def wikipedia_html(title: str) -> str:
    """Rendered HTML of an English Wikipedia article (with its reference list)."""
    data = _wiki_get({"action": "parse", "page": title, "prop": "text", "formatversion": 2,
                      "redirects": 1, "format": "json"}, 30)
    return (data.get("parse") or {}).get("text") or ""


def _strip(fragment: str) -> str:
    import html as _html
    fragment = re.sub(r"<style\b.*?</style>", " ", fragment, flags=re.S)
    # "384<span style=margin-left:.25em>399</span>": digit groups split only by tags
    fragment = re.sub(r"(?<=\d)(?:<[^>]+>)+(?=\d{3}(?!\d))", "", fragment)
    text = _html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    text = re.sub(r"(?<=\d)[\u2009\u202f\u00a0](?=\d{3}(?!\d))", ",", text)  # 384 399
    return " ".join(text.split())


def cited_urls(page_html: str, claim_text: str) -> list[str]:
    """External URLs Wikipedia cites for the block (paragraph, list item or table row)
    that states all of the claim's figures. Follows shortened footnotes ("Lang 2011,
    p. 3") to their bibliography entry. Table rows fall back to the table's caption notes.
    """
    import html as _html
    cq = [q for q in Q.parse(claim_text) if q.kind not in ("year", "decade")]
    if not cq:
        return []
    refs = {_html.unescape(m.group(1)): m.group(2) for m in
            re.finditer(r'<li id="([^"]+)"(.*?)</li>', page_html, re.S)}
    biblio = {_html.unescape(m.group(1)): m.group(2) for m in
              re.finditer(r'id="(CITEREF[^"]+)"(.*?)</cite>', page_html, re.S)}

    def urls_of(note: str) -> list[str]:
        body = refs.get(note, "")
        found = re.findall(r'href="(https?://[^"]+)"', body)
        for target in re.findall(r'href="#(CITEREF[^"]+)"', body):
            found += re.findall(r'href="(https?://[^"]+)"', biblio.get(_html.unescape(target),
                                                                     ""))
        return [_html.unescape(u) for u in found]

    out: list[str] = []
    for m in re.finditer(r"<(p|tr|li)\b([^>]*)>(.*?)</\1>", page_html, re.S):
        if 'id="cite' in m.group(2):
            continue  # the reference list itself
        ok, _ = Q.supported(cq, Q.parse(_strip(m.group(3))))
        if not ok:
            continue
        notes = re.findall(r'href="#(cite_note-[^"]+)"', m.group(3))
        if not notes and m.group(1) == "tr":
            start = page_html.rfind("<table", 0, m.start())
            head = page_html[start:page_html.find("</tr>", start)] if start >= 0 else ""
            notes = re.findall(r'href="#(cite_note-[^"]+)"', head)
        for n in notes:
            for u in urls_of(_html.unescape(n)):
                if u not in out:
                    out.append(u)
    return out


def figure_sources(research: Research, claims: list[tuple[str, str]], have_sites: set[str],
                   max_new: int = 4, html_for=wikipedia_html, fetch=fetch_any,
                   allowed=robots_allowed, pause_s: float = 1.0
                   ) -> tuple[list[Source], list[str]]:
    """Second sources for figure claims (``claims``: (claim id, text) lacking a second
    site): the references Wikipedia cites where it states the claim's figures. Reputable
    hosts only, robots.txt respected, one source per site, never a site already used."""
    log: list[str] = []
    out: list[Source] = []
    sites = set(have_sites)
    for s in research.sources:
        if len(out) >= max_new or not s.url or "wikipedia.org" not in str(s.url):
            continue
        title = s.title.removesuffix(" (Wikipedia)")
        try:
            page = html_for(title)
        except (FacelessError, OSError) as e:
            log.append(f"{title}: {e}")
            continue
        for cid, text in claims:
            for url in cited_urls(page, text):
                if len(out) >= max_new:
                    break
                if not reputable(url) or site_of(url) in sites:
                    continue
                if not allowed(url):
                    log.append(f"robots.txt disallows {url}")
                    continue
                try:
                    time.sleep(pause_s)
                    src = fetch(url, f"F{len(out) + 1}", topic=text, max_chars=4000)
                except Exception as e:  # noqa: BLE001 (site errors: try the next one)
                    log.append(f"{url}: {e}")
                    continue
                verdict, why, _ = assess(text, f"{src.title}. {src.excerpt}")
                if verdict != "supports":  # e.g. a paper's title only, no figures
                    log.append(f"{url}: does not state the figures ({why})")
                    continue
                src.notes = f"Cited by {s.title} for claim {cid}; fetched {date.today()}."
                out.append(src)
                sites.add(site_of(url))
                log.append(f"F{len(out)}: {url} (for claim {cid})")
    log.append(f"{len(out)} figure source(s) added")
    return out, log
