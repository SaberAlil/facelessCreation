"""Scripts, sources and photos prepared in advance for a topic.

``content/prepared/<topic id>.json`` (for example 2026-12-03-where.json)::

    {"question": "...",            # ignored when the topic's question is another one
     "sources": [{"id": "P1", "url": "...", "title": "...", "publisher": "..."}],
     "short": {"title": "...", "answer": "...", "platform": {...},
               "scenes": [{"say": "...", "photo": "File:Name.jpg", "label": "..."}]},
     "long":  {...}}

They replace only the local model's writing and the automatic search: the sources are read
again, every sentence goes through the fact check, and a photo is used only with a free
licence (the rule of ``commons``). A script from here counts as written by a person, so it
is never rewritten automatically."""

from __future__ import annotations

import logging
import time
from datetime import date
from pathlib import Path
from typing import Any

from . import library
from .assets import narration_sha
from .jobs import JobPaths
from .providers import commons
from .schemas import PlatformCopy, Research, Scene, Script, Source
from .util import FacelessError, read_json, safe_filename, word_count

log = logging.getLogger("faceless")

PROVIDER = "manual:prepared"
PAUSE_S = 1.5  # between two photo downloads


def load(content_dir: Path, topic_id: str | None, question: str) -> dict[str, Any] | None:
    f = content_dir / "prepared" / f"{topic_id}.json"
    if not topic_id or not f.is_file():
        return None
    d = read_json(f)
    return d if d.get("question") == question else None


def research(d: dict[str, Any], topic: str, max_chars: int, fetch: Any = None) -> Research:
    """The listed sources, read now; one that cannot be read is left out (it would confirm
    nothing). Unknown sites are marked like the web search marks them."""
    from .evidence import reputable
    from .research import fetch_any
    out = []
    for x in d.get("sources", []):
        url = str(x["url"])
        try:
            got = (fetch or fetch_any)(url, x["id"], topic=topic, max_chars=max_chars)
        except (FacelessError, OSError, ValueError) as e:
            log.warning("prepared source %s: %s", url, e)
            continue
        known = "wikipedia.org" in url or reputable(url)
        out.append(Source(**{**got.model_dump(), "id": x["id"],
                             "title": x.get("title") or got.title,
                             "publisher": x.get("publisher") or got.publisher,
                             "accessed": got.accessed or date.today().isoformat(),
                             "notes": got.notes if known else f"WEB: {got.notes}".strip()}))
    return Research(topic=topic, sources=out)


def script(d: dict[str, Any], shape: str, res: Research) -> Script | None:
    """The prepared script of one shape with one claim per sentence, or None."""
    from .providers.llm import add_claims
    x = d.get(shape)
    if not x:
        return None
    scenes = [Scene(id=f"s{n:02d}", narration=sc["say"])
              for n, sc in enumerate(x["scenes"], 1)]
    sc = Script(title=x["title"], hook=scenes[0].narration[:400], scenes=scenes,
                platform=PlatformCopy(**x.get("platform", {})), provider=PROVIDER,
                provider_meta={"answer_given": x.get("answer", "")})
    add_claims(sc, res)
    sc.provider_meta["words"] = word_count(sc.narration)
    return sc


def _download(p: commons.CommonsPhoto, dest: Path) -> None:
    """Many files in a row: at Wikimedia's pace, one more try after a "too many requests"."""
    time.sleep(PAUSE_S)
    try:
        commons.download(p, dest)
    except FacelessError as e:
        if "429" not in str(e):
            raise
        time.sleep(30 * PAUSE_S)
        commons.download(p, dest)


def add_photos(s: Any, db: Any, paths: JobPaths, sc: Script, d: dict[str, Any], shape: str,
               progress: Any = None) -> None:
    """Put the prepared photos into photos.json. A scene that was changed since, or has a
    choice already, is left alone; so is a photo whose licence is not free any more."""
    from . import photos
    if not sc.provider.startswith(PROVIDER):
        return
    listed = (d.get(shape) or {}).get("scenes", [])
    by_text = {" ".join(x["say"].split()): x for x in listed if x.get("photo")}
    scenes = photos.load(paths)
    todo = [(scene, x) for scene in sc.scenes
            if (x := by_text.get(" ".join(scene.narration.split())))
            and scenes.get(scene.id, {}).get("narration_sha") != narration_sha(scene)]
    for n, (scene, x) in enumerate(todo):
        if progress:
            progress("Fetching the chosen photos", n, len(todo))
        try:
            p = commons.file_photo(x["photo"], s.visuals.commons_licenses, photos.MIN_SIDE)
            if p is None:
                log.warning("prepared photo %s: not usable (licence, type or size)", x["photo"])
                continue
            dest = s.cache_dir / "commons" / f"photo-{safe_filename(p.title)[:90]}"
            if dest.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                dest = dest.with_suffix(".jpg")
            if not dest.is_file():
                _download(p, dest)
            entity = x.get("who") or x.get("label") or ""
            ok, why = photos.person_ok(s, dest, entity, f"{p.title} {p.description}")
            if not ok:
                log.warning("prepared photo %s: %s", x["photo"], why)
                dest.unlink(missing_ok=True)
                continue
            a = library.add_asset(
                db, s.library_dir, dest, license=p.license, license_url=p.license_url,
                commercial_use=True, source_url=p.page_url, creator=p.artist,
                attribution=commons.attribution(p),
                attribution_required=p.attribution_required, provider="commons",
                title=p.title, tags=[], notes=p.description)
            scenes[scene.id] = {"library_id": a.id, "entity": entity,
                                "label": str(x.get("label", ""))[:80], "highlight": None,
                                "manual": True, "people": why, "tried": [p.title],
                                "narration_sha": narration_sha(scene)}
        except (FacelessError, OSError) as e:
            log.warning("prepared photo %s: %s", x["photo"], e)
    photos.save(paths, scenes)
