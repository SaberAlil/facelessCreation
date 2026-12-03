"""One web search per topic: the question is searched and the first usable results are read.

Engine: DuckDuckGo's plain HTML results (html.duckduckgo.com). Its robots.txt allows every
path and its terms contain no ban on automated reading (both read 3 Dec 2026). It is used
like a person would: an honest user agent, one request per question, spaced and cached for a
month. A challenge page or an error means "not now": nothing is searched for an hour and the
research goes on with Wikipedia and its references. Challenges are never worked around.

Results are read only where the site's robots.txt allows it, and are untrusted text: they
reach the writer as data, and a fact counts as confirmed only with a second, independent
site of which at least one is Wikipedia or a trusted institution (evidence.py)."""

from __future__ import annotations

import hashlib
import html
import json
import logging
import re
import time
import urllib.parse
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

from .research import WIKI_UA, fetch_source
from .resources import file_lock
from .schemas import Source
from .util import FacelessError, write_json

log = logging.getLogger("faceless")

ENDPOINT = "https://html.duckduckgo.com/html/"
GAP_S = 25.0  # between two searches
COOL_S = 3600.0  # after a challenge or an error
CACHE_DAYS = 30
WEB = "WEB:"  # notes of a source that is not on the trusted list
# not articles: social, video, shops, forums, homework and document mills, AI answer pages
_SKIP = re.compile(
    r"(^|\.)(youtube|youtu|tiktok|facebook|instagram|twitter|x|reddit|quora|pinterest|linkedin|"
    r"amazon|ebay|alibaba|aliexpress|etsy|walmart|fandom|wikihow|answers|brainly|chegg|"
    r"coursehero|studocu|scribd|slideshare|slideplayer|quizlet|prezi|academia|researchgate|"
    r"tumblr|medium|blogspot|wordpress|weebly|wixsite|perplexity|chatgpt|openai|grokipedia|"
    r"alamy|shutterstock|gettyimages|istockphoto|dreamstime|duckduckgo|archive|wikimedia|"
    r"wiktionary|wikidata|dbpedia|everybodywiki|alchetron|kiddle)\.[a-z.]+$", re.I)


def parse(page: str) -> list[tuple[str, str]]:
    """(title, url) of the results on a page, ads left out."""
    out = []
    for m in re.finditer(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S):
        href = html.unescape(m.group(1))
        u = urllib.parse.urlparse(href)
        url = urllib.parse.parse_qs(u.query).get("uddg", [href])[0]
        if "duckduckgo.com/y.js" in url or not url.startswith(("http://", "https://")):
            continue  # advertisement
        title = " ".join(html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).split())
        if url not in [x for _t, x in out]:
            out.append((title, url))
    return out


def search(query: str, cache_dir: Path, lock_dir: Path,
           get: Callable[[str], tuple[int, str]] | None = None,
           now: Callable[[], float] = time.time,
           sleep: Callable[[float], None] = time.sleep) -> tuple[list[tuple[str, str]], str]:
    """(results, note). [] with the reason when nothing could be searched."""
    d = cache_dir / "websearch"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{hashlib.sha256(query.lower().encode()).hexdigest()[:24]}.json"
    if f.is_file() and now() - f.stat().st_mtime < CACHE_DAYS * 86400:
        return [tuple(x) for x in json.loads(f.read_text(encoding="utf-8"))], "web search (cached)"
    state_f = d / "state.json"
    with file_lock(lock_dir, "websearch", "websearch", 120):
        state = json.loads(state_f.read_text()) if state_f.is_file() else {}
        if now() < state.get("blocked_until", 0):
            mins = round((state["blocked_until"] - now()) / 60)
            return [], f"web search is resting for {mins} more minute(s)"
        wait = state.get("last", 0) + GAP_S - now()
        if wait > 0:
            sleep(min(wait, GAP_S))
        try:
            status, page = (get or _get)(query)
        except (OSError, httpx.HTTPError) as e:
            status, page = 0, str(e)
        found = parse(page) if status == 200 else []
        state["last"] = now()
        if status != 200 or not found:  # 202 = challenge page
            state["blocked_until"] = now() + COOL_S
            write_json(state_f, state)
            return [], f"web search not available now (status {status}): resting for an hour"
        write_json(state_f, state)
        write_json(f, found)
        return found, f"web search: {len(found)} results"


def _get(query: str) -> tuple[int, str]:
    r = httpx.get(ENDPOINT, params={"q": query}, headers={"User-Agent": WIKI_UA}, timeout=15)
    return r.status_code, r.text[:400_000]


def _grams(text: str, n: int = 8) -> set[tuple[str, ...]]:
    w = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def copied(text: str, others: list[str], share: float = 0.15) -> bool:
    """Mostly the same wording as a source we have (a Wikipedia mirror confirms nothing)."""
    mine = _grams(text)
    return bool(mine) and any(len(mine & _grams(o)) / len(mine) > share for o in others)


def web_sources(question: str, subject: str, results: list[tuple[str, str]], have: list[Source],
                keep: int = 3, max_chars: int = 4000, fetch: Any = None, allowed: Any = None,
                ) -> tuple[list[Source], list[str]]:
    """The first ``keep`` results that can be read and are about the subject; results on
    trusted sites (evidence.REPUTABLE_SUFFIXES) first, else in the engine's order."""
    from .evidence import names_subject, reputable, robots_allowed, site_of
    fetch, allowed = fetch or fetch_source, allowed or robots_allowed
    sites = {site_of(str(s.url)) for s in have if s.url}
    cand: list[tuple[int, str, bool]] = []
    for rank, (_title, url) in enumerate(results[:10], 1):
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        site = site_of(url)
        if not host or _SKIP.search(host) or "wikipedia.org" in host or site in sites or \
                url.lower().split("?")[0].endswith((".pdf", ".doc", ".docx", ".ppt", ".pptx")):
            continue
        sites.add(site)
        cand.append((rank, url, reputable(url)))
    cand.sort(key=lambda c: not c[2])  # stable: trusted sites first
    out: list[Source] = []
    notes: list[str] = []

    def read(c: tuple[int, str, bool]) -> Source | str:
        rank, url, trusted = c
        try:
            if not allowed(url):
                return f"{url}: robots.txt does not allow it"
            src = fetch(url, f"G{rank}", topic=question, max_chars=max_chars)
        except (FacelessError, OSError, httpx.HTTPError, ValueError) as e:
            return f"{url}: {str(e)[:120]}"
        if len(src.excerpt) < 500:
            return f"{url}: too little text"
        if not names_subject(subject or question, f"{src.title} {src.excerpt}"):
            return f"{url}: not about {subject or question}"
        src.notes = ("" if trusted else f"{WEB} ") + \
            f"Result {rank} of the web search for “{question}”, read automatically."
        return src

    for k in range(0, len(cand), 4):  # different sites: read side by side
        if len(out) >= keep:
            break
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(read, cand[k:k + 4]))
        for r in got:
            if isinstance(r, str):
                notes.append(r)
            elif len(out) < keep:
                if copied(r.excerpt, [s.excerpt for s in [*have, *out]]):
                    notes.append(f"{r.url}: copies another source")
                    continue
                notes.append(f"{r.id}: {r.url}")
                out.append(r)
    return out, notes
