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
import re
import time
import urllib.robotparser
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlparse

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


def robots_allowed(url: str, agent: str = WIKI_UA) -> bool:
    """robots.txt says we may fetch this URL (unreadable robots.txt = not allowed)."""
    u = urlparse(url)
    base = f"{u.scheme}://{u.netloc}"
    if base not in _ROBOTS:
        rp = urllib.robotparser.RobotFileParser(f"{base}/robots.txt")
        try:
            rp.read()
        except OSError:
            rp = None
        _ROBOTS[base] = rp
    rp = _ROBOTS[base]
    return bool(rp and rp.can_fetch(agent, url))


def wikipedia_references(title: str, limit: int = 60) -> list[str]:
    """External links (mostly the cited references) of an English Wikipedia article."""
    data = _wiki_get({"action": "query", "prop": "extlinks", "titles": title,
                      "ellimit": limit, "redirects": 1, "format": "json"}, 20)
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    return [x.get("*") or x.get("url", "") for x in page.get("extlinks", [])]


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
        for url in links:
            if len(out) >= max_new:
                break
            if site_of(url) in have:
                continue
            if not allowed(url):
                log.append(f"robots.txt disallows {url}")
                continue
            n += 1
            sid = f"E{len(out) + 1}"
            try:
                time.sleep(pause_s)
                src = fetch(url, sid, topic=topic, max_chars=max_chars)
            except Exception as e:  # noqa: BLE001 (network/site errors: try the next one)
                log.append(f"{url}: {e}")
                continue
            if len(src.excerpt) < 500:  # landing pages, paywalls, abstracts only
                log.append(f"{url}: too little text")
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


_NUM = re.compile(r"(?<![\w.])[-−+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?")


def _numbers(text: str) -> set[str]:
    return {m.replace(",", "").replace("−", "-").lstrip("+").rstrip(".") for m in _NUM.findall(text)}


def _names(text: str) -> set[str]:
    """Capitalised words not at the start of a sentence (names, places, organisations)."""
    out = set()
    for sent in re.split(r"(?<=[.!?])\s+", text):
        words = re.findall(r"[A-Za-z][A-Za-z'-]+", sent)
        out |= {w.lower() for w in words[1:] if w[0].isupper() and w.lower() not in _STOPWORDS}
    return out


def _content(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z][a-z'-]+", text.lower())
            if w not in _STOPWORDS and len(w) > 2}


def supports(claim: str, source_text: str, min_overlap: float = 0.6) -> tuple[bool, str]:
    """Word-overlap support: (ok, reason). All numbers and names of the claim must be in
    the source, and at least ``min_overlap`` of its content words."""
    low = source_text.lower()
    src_nums = _numbers(source_text)
    missing_nums = sorted(_numbers(claim) - src_nums)
    if missing_nums:
        return False, f"numbers not in source: {', '.join(missing_nums)}"
    missing_names = sorted(n for n in _names(claim) if n not in low)
    if missing_names:
        return False, f"names not in source: {', '.join(missing_names)}"
    words = _content(claim)
    if not words:
        return False, "no content words"
    src_words = _content(source_text)
    share = len(words & src_words) / len(words)
    if share < min_overlap:
        return False, f"only {share:.0%} of the claim's words in source"
    return True, f"{share:.0%} word overlap"


@dataclass
class ClaimEvidence:
    claim_id: str
    text: str
    status: str  # verified | primary | single_source | unsupported
    supported_by: list[str] = field(default_factory=list)
    sites: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class EvidenceReport:
    status: str  # verified | insufficient
    method: str
    claims: list[ClaimEvidence]
    uncovered_numbers: list[str]
    problems: list[str]
    checked: str = field(default_factory=lambda: date.today().isoformat())

    def to_dict(self) -> dict:
        return asdict(self)


def check_evidence(script: Script, research: Research, min_sites: int = 2,
                   texts: dict[str, str] | None = None) -> EvidenceReport:
    """Claim-by-claim support check (see module doc). ``texts``: full source texts by
    source id (default: the research excerpts). Fails closed."""
    if texts is None:
        texts = {s.id: f"{s.title}. {s.excerpt}" for s in research.sources if s.excerpt}
    primary = {s.id for s in research.sources if s.notes.upper().startswith("PRIMARY:")}
    sites = {s.id: site_of(str(s.url)) if s.url else s.id for s in research.sources}
    out: list[ClaimEvidence] = []
    for c in script.claims:
        ce = ClaimEvidence(c.id, c.text, "unsupported")
        for sid, text in texts.items():
            ok, why = supports(c.text, text)
            if ok:
                ce.supported_by.append(sid)
            elif sid in c.source_ids:
                ce.notes.append(f"{sid}: {why}")
        ce.sites = sorted({sites[s] for s in ce.supported_by})
        if len(ce.sites) >= min_sites:
            ce.status = "verified"
        elif any(s in primary for s in ce.supported_by):
            ce.status = "primary"
        elif ce.supported_by:
            ce.status = "single_source"
        out.append(ce)
    claimed = set().union(*(_numbers(c.text) for c in script.claims)) if script.claims \
        else set()
    uncovered = sorted(_numbers(script.narration) - claimed)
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
    return EvidenceReport(
        status="insufficient" if problems else "verified",
        method="word-overlap support against cached source text (not semantic entailment)",
        claims=out, uncovered_numbers=uncovered, problems=problems)
