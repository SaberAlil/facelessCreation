"""Licensed real photos inside animated videos (opt-in per video: option "photos").

A photo is shown only where the narration *names* what it shows: people, places, objects
("Southdale Center", "Marie Curie") are read from the scene and a photo is accepted only
when its title or description contains that name. Sources: the job's Wikipedia articles,
the named thing's own article, then Wikimedia Commons. Names are ambiguous ("Northland
Mall" exists in several states), so a photo must also be tied to this video: it is in one of
its research articles, or its text (or the named thing's article) mentions another name of
the script.

Scenes without such a name may show the video's *subject* ("tropical rainforests"): a photo
from its articles or a search, which must name the subject (or come from its article) and
share a specific word with what the scene says ("canopy", "logging"); a scene naming the
subject itself may show any photo that names it.

Licences are the commons rule
(public domain, CC0, CC BY; never share-alike or non-commercial). The label is the file's
own title (plus the year it was taken), never an invented caption.

People: a recognisable person in the foreground is refused, except a portrait of someone
the scene names who died at least ``DEATH_YEARS`` years ago, with one main face.

Choices live in <job>/photos.json, so re-planning keeps them; every photo still needs the
owner's approval (rights start unreviewed). Nothing here uses AI images.
"""

from __future__ import annotations

import contextlib
import logging
import re
from datetime import date
from typing import Any

from . import library, media
from .assets import _from_library, _scene_words, narration_sha, person_in_foreground, photo_score
from .jobs import JobPaths
from .providers import commons
from .research import _stem, bare_subject, mentions_subject, topic_terms
from .schemas import LibraryAsset, SceneAsset, Script
from .util import FacelessError, read_json, safe_filename, write_json

log = logging.getLogger("faceless")

MAX_SHARE = 0.4      # of the scenes
MAX_SHORT = 4        # photos in a Short
MIN_SIDE = 480       # px: smaller pictures are unreadable even as a framed print
DEATH_YEARS = 20
# plain text scenes a photo may replace
REPLACEABLE = ("FactCard", "ObjectAnimation", "ObjectRow", "SceneryAnimation")
FIXED = ("QuestionReveal", "AnswerReveal", "Timeline", "Ranking")

_CAP = r"[A-Z][A-Za-zÀ-ÿ0-9'’.&-]*"
_NAME = re.compile(rf"\b{_CAP}(?:\s+(?:(?:of|the|de|van|von|di|da|and)\s+)?{_CAP})+")
_NOT_NAMES = {"the", "a", "an", "in", "on", "at", "by", "but", "and", "when", "while", "before",
              "after", "this", "that", "his", "her", "its", "it", "for", "from", "with", "as",
              "january", "february", "march", "april", "may", "june", "july", "august",
              "september", "october", "november", "december", "monday", "tuesday",
              "wednesday", "thursday", "friday", "saturday", "sunday", "today", "then", "take"}


def entities(text: str) -> list[str]:
    """Names of two or more capitalised words ("Victor Gruen", "Mall of America"); leading
    sentence words ("In Southdale Center") and dates are removed."""
    out: list[str] = []
    for m in _NAME.finditer(" ".join(text.split())):
        words = m.group(0).split()
        while words and words[0].lower().strip(".,") in _NOT_NAMES:
            words.pop(0)
        while words and words[-1].lower().strip(".,") in _NOT_NAMES | {"of", "the"}:
            words.pop()
        words = [re.sub(r"['’]s$", "", w).strip(".,'’") for w in words]
        name = " ".join(w for w in words if w)
        if len(words) >= 2 and name not in out:
            out.append(name)
    return out


# words that are part of many names: alone they identify nothing
_GENERIC = {"center", "centre", "mall", "store", "stores", "company", "national", "american",
            "world", "war", "united", "states", "university", "institute", "north", "south",
            "east", "west", "new", "great", "street", "city", "park", "house", "museum",
            "federation", "association", "day", "shopping", "international", "island", "john"}
# events and eras: a search finds maps and collages, not what the sentence means
_EVENTS = re.compile(r"^(world war|cold war|great depression|middle ages|industrial revolution|"
                     r"black friday|cyber monday|united states|thanksgiving)", re.I)


def vocabulary(script: Script, extra: list[str]) -> list[str]:
    """The video's names: those in the script, plus proper-name titles of its sources."""
    out = [e for sc in script.scenes for e in entities(sc.narration)]
    out += [e for t in extra for e in [re.sub(r"\s*\([^)]*\)", "", t).strip()]
            if e in entities(e)]
    return [e for e in dict.fromkeys(out) if not _EVENTS.match(e)]


def distinctive(name: str) -> list[str]:
    """Words of a name that identify it ("Southdale" in "Southdale Center")."""
    return [w for w in re.findall(r"[A-Za-zÀ-ÿ]+", name)
            if len(w) > 3 and w.lower() not in _GENERIC]


def shows(entity: str, text: str, loose: bool) -> bool:
    """The photo's text names the thing; inside an article tied to this video one
    distinctive word is enough ("Southdale Shopping Center" for "Southdale Center")."""
    return names(entity, text) or loose and any(names(w, text) for w in distinctive(entity))


def named_in(text: str, vocab: list[str]) -> list[str]:
    """Names of the vocabulary a scene mentions: in full first, then by one distinctive
    word ("Gruen" → "Victor Gruen")."""
    full = [e for e in vocab if names(e, text)]
    short = []
    for e in vocab:
        words = distinctive(e)
        if e not in full and any(re.search(rf"\b{re.escape(w)}\b", text) for w in words) and \
                not any(set(words) & set(f.split()) for f in full):
            short.append(e)
    return full + short


def names(phrase: str, text: str) -> bool:
    """``text`` contains the name as a phrase (word order kept, separators ignored)."""
    words = re.findall(r"[a-z0-9à-ÿ]+", phrase.lower())
    return bool(words) and re.search(r"\b" + r"[\W_]+".join(map(re.escape, words)) + r"\b",
                                     text.lower()) is not None


def label_of(photo: commons.CommonsPhoto, entity: str, words: set[str] = frozenset()) -> str:
    """What the file itself says it shows: its title without file noise, plus the year.
    A title that does not name the thing (or, for the video's subject, one of the scene's
    ``words``) gives no label (the owner may type one): writing the name would claim the
    picture shows it (a newspaper page about a person)."""
    t = re.sub(r"^File:|\.(?:jpe?g|png|tiff?)$", "", photo.title, flags=re.I).replace("_", " ")
    t = re.sub(r"\((?:cropped|retouched|restored|\d+)\)|\s-\sDPLA.*$|(?<=\))-\d$", "", t)
    t = re.sub(r"^[\d\W]+(?=[A-Za-z])", "", " ".join(t.split())).strip(" -,.")
    if not shows(entity, t, True) and not words & specific(t):
        return ""
    if len(t) > 60:
        t = t[:60].rsplit(" ", 1)[0].rstrip(" -,.") + "…"
    year = getattr(photo, "year", "")
    return f"{t}, {year}" if year and year not in t else t


# words that say nothing about what a picture shows
_VAGUE = {
    "across", "after", "against", "also", "among", "area", "aren", "around", "because",
    "been", "before", "between", "called", "central", "century", "change", "city",
    "complex", "condition", "could", "create", "created", "creating", "day",
    "different", "doesn", "during", "each", "early", "earth", "east", "effect", "even",
    "example", "file", "first", "form", "global", "great", "had", "has", "have", "here",
    "high", "home", "human", "image", "isn", "key", "kind", "known", "large", "level",
    "life", "long", "made", "million", "modern", "month", "national", "natural", "near",
    "new", "north", "number", "old", "only", "open", "other", "part", "people",
    "percent", "photo", "picture", "place", "planet", "process", "region", "research",
    "rich", "role", "scientist", "show", "single", "small", "south", "species",
    "stable", "state", "study", "such", "system", "than", "that", "then", "there",
    "these", "this", "those", "thousand", "through", "time", "today", "type", "unique",
    "used", "using", "view", "was", "were", "west", "while", "will", "within",
    "without", "world", "would", "year"}


def specific(text: str) -> set[str]:
    """Stems of the words that say what a text is about ("canopy", "fungi")."""
    return {_stem(w) for w in topic_terms(text) if len(w) > 3 and not w.isdigit()
            and w not in _VAGUE and _stem(w) not in _VAGUE}


# pictures that are not photos of the thing
_MADE_UP = re.compile(r"\bAI[- ](?:generated|image|art)|artificial intelligence|midjourney|"
                      r"dall-?e\b|stable diffusion|generated (?:by|with|using)|"
                      r"\brender(?:ing|ed)?\b|greenhouse|botanic(?:al)? garden|"
                      r"\b(?:charts?|graphs?|diagrams?|infographics?|posters?|logos?|maps?|"
                      r"screenshots?|coat of arms|per capita|our ?world ?in ?data)\b|"
                      r"\bzoo\b|\bmodel of\b|\bstamp\b", re.I)


def subject_pool(s: Any, subject: str, article: list) -> list:
    """Free photos of the video's subject: its articles', then Commons files whose text
    names it. [] when it is not a thing one can search for. (Openverse is not used: Flickr
    "photos" there include AI images and greenhouses.)"""
    out: dict[str, Any] = {p.title: p for p in article}
    single = " ".join(_stem(w) for w in subject.split())
    for q in dict.fromkeys([subject, single]):
        with contextlib.suppress(FacelessError, OSError):
            for p in commons.search(f'"{q}"', s.visuals.commons_licenses, MIN_SIDE, 30):
                out.setdefault(p.title, p)
    return [p for p in out.values() if not _MADE_UP.search(f"{p.title} {p.description} {p.artist}")]


def subject_candidates(sc, subject: str, article: list, pool: list, used: set[str]) -> list:
    """Photos of the subject that fit this scene, best first (see the module text)."""
    own = {p.title for p in article}
    base = specific(subject)
    said = specific(sc.narration) - base
    head = subject.split()[-1]  # "rainforests" in "tropical rainforests"
    about = mentions_subject(subject, sc.narration) or \
        len(head) > 6 and mentions_subject(head, sc.narration)
    ranked = []
    for i, p in enumerate(pool):
        if p.title in used or min(p.width, p.height) < MIN_SIDE or _EVENTS.match(p.title[5:]):
            continue
        text = f"{p.title} {p.description}"
        named = mentions_subject(subject, text.replace("_", " "))
        both, title = said & specific(text), said & specific(p.title)
        # with nothing but the subject in common (storm clouds over a forest, for a scene
        # about medicine) the photo's own title must name it
        fits = (both or about and mentions_subject(head, p.title.replace("_", " "))) if named else \
            p.title in own and (title or len(both) > 1)
        if not fits:
            continue
        ranked.append((len(title), len(both), named, -i, p))
    return [r[-1] for r in sorted(ranked, key=lambda r: r[:4], reverse=True)]


def death_year(name: str, fetch=None) -> int | None:
    """Year a person died, from the dates opening their Wikipedia article, or None (no
    article, not a person, still alive, dates not given)."""
    if fetch is None:
        from .research import _wiki_get

        def fetch(title: str) -> str:
            d = _wiki_get({"action": "query", "prop": "extracts", "exintro": 1, "redirects": 1,
                           "explaintext": 1, "format": "json", "titles": title}, 20)
            page = next(iter(d.get("query", {}).get("pages", {}).values()), {})
            return page.get("extract") or ""
    try:
        intro = fetch(name)[:500]
    except (FacelessError, OSError):
        return None
    m = re.search(r"\([^)]*?\b(1\d{3}|20\d{2})\b[^)]*?[–-][^)]*?\b(1\d{3}|20\d{2})\b[^)]*\)", intro)
    return int(m.group(2)) if m and int(m.group(2)) > int(m.group(1)) else None


def main_faces(s: Any, path) -> int:
    """Faces at least half as tall as the largest one (1 = a portrait of one person)."""
    from .faces import detect
    _w, _h, faces = detect(path, s.project_root / "models")
    top = max((h for h, _ in faces), default=0)
    return sum(h >= top * 0.5 for h, _ in faces)


def person_ok(s: Any, path, entity: str, text: str, died=death_year) -> tuple[bool, str]:
    """May this picture be used as far as people are concerned? (ok, why)"""
    why = person_in_foreground(s, path)
    if not why:
        return True, ""
    if not shows(entity, text, True):
        return False, why
    year = died(entity)
    if year is None or date.today().year - year < DEATH_YEARS:
        return False, f"{why}; not a historical person"
    n = main_faces(s, path)
    if n != 1:
        return False, f"{why}; {n} main faces"
    return True, f"historical portrait: {entity} died in {year}"


# ------------------------------------------------------------------- choices
def load(paths: JobPaths) -> dict[str, dict]:
    f = paths.root / "photos.json"
    return read_json(f).get("scenes", {}) if f.is_file() else {}


def save(paths: JobPaths, scenes: dict[str, dict]) -> None:
    write_json(paths.root / "photos.json", {"scenes": scenes})


def weak_picture(path: Any, seen: list[Any] | None = None) -> str:
    """Why a photo would look bad on screen ("" = fine): dark and busy (a forest floor at
    dusk; an image of space is dark and smooth), blurred, or almost the same as one already
    used in this video (``seen``: small pictures of those)."""
    import cv2
    im = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if im is None:
        return ""  # not readable here: the other checks decide
    k = 640 / max(im.shape)
    small = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    detail = float(cv2.Laplacian(small, cv2.CV_64F).var())
    if small.mean() < 58 and sorted(small.ravel())[int(small.size * 0.9)] < 115 and detail > 1500:
        return "too dark"
    if small.mean() > 50 and detail < 45:
        return "blurred"
    if float((small > 242).mean()) > 0.6:
        return "a chart, a drawing or a page rather than a photo"
    if seen is not None:
        tiny = cv2.resize(im, (16, 16), interpolation=cv2.INTER_AREA).astype("float32")
        tiny -= tiny.mean()
        for other in seen:
            norm = float((tiny ** 2).sum() * (other ** 2).sum()) ** 0.5
            if norm and float((tiny * other).sum()) / norm > 0.93:
                return "almost the same as another photo"
        seen.append(tiny)
    return ""


def drop_automatic(paths: JobPaths) -> None:
    """Forget automatic picks (re-pick); the owner's own choices stay."""
    save(paths, {k: v for k, v in load(paths).items() if v.get("manual")})


def article_text(title: str) -> str:
    from .research import _wiki_get
    d = _wiki_get({"action": "query", "prop": "extracts", "redirects": 1, "explaintext": 1,
                   "format": "json", "titles": title}, 20)
    return next(iter(d.get("query", {}).get("pages", {}).values()), {}).get("extract") or ""


def _online(s: Any, entity: str, context: list[str] | None
            ) -> tuple[list[commons.CommonsPhoto], list[commons.CommonsPhoto]]:
    """Free photos from the named thing's own Wikipedia article (when it mentions another
    name of this video) and from a Commons search (when the photo's text does).
    ``context`` None: the owner typed the search and judges the result."""
    def tied(text: str) -> bool:
        return context is None or any(names(c, text) for c in context)

    v = s.visuals
    own: list[commons.CommonsPhoto] = []
    found: list[commons.CommonsPhoto] = []
    with contextlib.suppress(FacelessError, OSError):
        if tied(article_text(entity)):
            own += commons.article_photos(
                f"https://en.wikipedia.org/wiki/{entity.replace(' ', '_')}",
                v.commons_licenses, MIN_SIDE, 0)
    with contextlib.suppress(FacelessError, OSError):
        found += [p for p in commons.search(f'"{entity}"', v.commons_licenses, MIN_SIDE, 12)
                  if tied(f"{p.title} {p.description}")]
    return own, found


def _candidates(s: Any, sc, entity: str, article: list, used: set[str],
                seen_online: dict[str, tuple], context: list[str] | None
                ) -> list[commons.CommonsPhoto]:
    """Usable photos naming ``entity``, best first (title match, then scene words)."""
    if entity not in seen_online:  # one lookup per name and run
        words = {w.lower() for w in entity.split()}
        seen_online[entity] = _online(s, entity, None if context is None else [
            c for c in context if not words & {w.lower() for w in c.split()}])
    own, searched = seen_online[entity]
    in_article = {p.title for p in [*article, *own]}
    found = [*article, *own, *searched]
    scene, name = _scene_words(sc, entity)
    seen: set[str] = set()
    ranked = []
    for i, p in enumerate(found):
        if p.title in seen or p.title in used or min(p.width, p.height) < MIN_SIDE:
            continue
        seen.add(p.title)
        loose = p.title in in_article
        if not shows(entity, f"{p.title} {p.description}", loose):
            continue
        ranked.append((shows(entity, p.title, loose), photo_score(f"{p.title} {p.description}",
                                                           scene, name), -i, p))
    return [r[-1] for r in sorted(ranked, key=lambda r: r[:3], reverse=True)]


def _entry(s: Any, db: Any, sc, entity: str, photos: list, tried: list[str],
           died=death_year, words: set[str] = frozenset(),
           seen: list[Any] | None = None) -> dict | None:
    """Download the first acceptable photo and describe it, or None."""
    for p in photos[:6]:
        tried.append(p.title)
        dest = s.cache_dir / "commons" / f"photo-{safe_filename(p.title)[:90]}"
        if dest.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            dest = dest.with_suffix(".jpg")
        try:
            if not dest.is_file():
                commons.download(p, dest)
            ok, why = person_ok(s, dest, entity, f"{p.title} {p.description}", died)
            if ok and seen is not None and (bad := weak_picture(dest, seen)):
                log.info("photo %s: %s", p.title, bad)
                ok = False
        except (FacelessError, OSError) as e:
            log.info("photo %s: %s", p.title, e)
            continue
        if not ok:
            dest.unlink(missing_ok=True)
            continue
        a = library.add_asset(
            db, s.library_dir, dest, license=p.license, license_url=p.license_url,
            commercial_use=True, source_url=p.page_url, creator=p.artist,
            attribution=commons.attribution(p), attribution_required=p.attribution_required,
            provider="commons", title=p.title, tags=entity.lower().split(),
            notes=p.description, move=True)
        return {"library_id": a.id, "entity": entity, "label": label_of(p, entity, words)[:80],
                "highlight": None, "manual": False, "people": why, "tried": tried,
                "narration_sha": narration_sha(sc)}
    return None


def pick(s: Any, db: Any, paths: JobPaths, script: Script, types: dict[str, str],
         article: list, vocab: list[str], died=death_year, progress=None, search: bool = True,
         subject: str = "") -> dict[str, dict]:
    """Fill photos.json: keep choices whose narration is unchanged, then (``search``) look
    for photos for the other plain text scenes. ``types``: the plan without photos, per
    scene id."""
    old = load(paths)
    by_id = {sc.id: sc for sc in script.scenes}
    # a photo chosen for the opening scene goes behind the hook (scene_plan), so it stays
    keep = {k: v for k, v in old.items() if k in by_id and (
        types.get(k) not in FIXED or (types.get(k) == "QuestionReveal" and v.get("manual")))
            and v.get("narration_sha") == narration_sha(by_id[k])}
    used = {t for v in keep.values() for t in v.get("tried", [])}
    ids = [sc.id for sc in script.scenes]
    limit = int(len(ids) * MAX_SHARE)
    if s.render.height > s.render.width:
        limit = min(limit, MAX_SHORT)
    shown = {k for k, v in keep.items() if not v.get("off")}
    online: dict[str, tuple] = {}
    seen: list[Any] = []  # small copies of the photos used, to refuse near-duplicates
    for v in keep.values():
        if v.get("library_id") and not v.get("off"):
            with contextlib.suppress(FacelessError):
                weak_picture(s.library_dir / library.get_asset(db, v["library_id"]).path, seen)
    for i, sc in enumerate(script.scenes):
        if progress:
            progress("Looking for real photos", i, len(ids))
        if not search or len(shown) >= limit:
            break
        near = {ids[k] for k in (i - 1, i + 1) if 0 <= k < len(ids)}
        if sc.id in keep or types.get(sc.id) not in REPLACEABLE or shown & near:
            continue
        for ent in named_in(sc.narration, vocab)[:3]:
            e = _entry(s, db, sc, ent, _candidates(s, sc, ent, article, used, online, vocab),
                       [], died, seen=seen)
            if e:
                keep[sc.id] = e
                used |= set(e["tried"])
                shown.add(sc.id)
                break
    subject = bare_subject(re.sub(r"\s*\([^)]*\)", "", subject))
    pool = subject_pool(s, subject, article) \
        if search and specific(subject) and len(shown) < limit else []
    if pool:
        # every free scene, spread over the video rather than only its beginning
        free = [(i, sc) for i, sc in enumerate(script.scenes)
                if sc.id not in keep and types.get(sc.id) in REPLACEABLE]
        free.sort(key=lambda x: (x[0] % 3, x[0]))
        # first the scenes a photo's own title fits ("a single road"), then the others
        for exact, (i, sc) in [(True, x) for x in free] + [(False, x) for x in free]:
            if len(shown) >= limit:
                break
            if sc.id in keep or {ids[k] for k in (i - 1, i + 1) if 0 <= k < len(ids)} & shown:
                continue
            words = specific(sc.narration) - specific(subject)
            found = subject_candidates(sc, subject, article, pool, used)
            if exact:
                found = [p for p in found if words & specific(p.title)]
            e = _entry(s, db, sc, subject, found, [], died, specific(sc.narration), seen)
            if e:
                keep[sc.id] = e
                used |= set(e["tried"])
                shown.add(sc.id)
    save(paths, keep)
    return keep


def change(s: Any, db: Any, paths: JobPaths, script: Script, scene_id: str, types: dict[str, str],
           article: list, vocab: list[str], action: str, query: str = "", upload: Any = None,
           label: str | None = None, highlight: list[float] | None = None,
           died=death_year, subject: str = "") -> None:
    """One owner action on a scene: photo (next one) | search (words) | upload | remove |
    edit (label and highlight)."""
    scenes = load(paths)
    sc = next((x for x in script.scenes if x.id == scene_id), None)
    if sc is None:
        raise FacelessError(f"no scene {scene_id}")
    if types.get(scene_id) in FIXED and action != "remove":
        raise FacelessError("the question, answer, timeline and ranking scenes stay animated")
    cur = scenes.get(scene_id) or {}
    tried = list(cur.get("tried", []))
    base = {"narration_sha": narration_sha(sc), "manual": True}
    if action == "remove":
        scenes[scene_id] = {**base, "off": True, "tried": tried}
    elif action == "edit":
        if not cur or cur.get("off"):
            raise FacelessError("this scene has no photo")
        scenes[scene_id] = {**cur, **base, "label": " ".join((label or "").split())[:80],
                            "highlight": highlight}
    elif action == "upload":
        a = library.add_asset(db, s.library_dir, upload, license="Uploaded by you (own or "
                              "licensed media)", commercial_use=True, provider="upload",
                              title=upload.name, tags=[], move=True)
        if a.kind != "image":
            raise FacelessError("upload a photo (.jpg, .png, .webp) for a photo scene")
        scenes[scene_id] = {**base, "library_id": a.id, "label": "", "highlight": None,
                            "people": "", "tried": tried}
    elif action in ("photo", "search"):
        wanted = [" ".join(query.split())] if action == "search" else \
            [cur["entity"]] if cur.get("entity") else named_in(sc.narration, vocab)[:3]
        subject = bare_subject(re.sub(r"\s*\([^)]*\)", "", subject))
        if action == "photo" and subject and wanted in ([], [subject]):
            wanted = [subject]
        if not wanted or not wanted[0]:
            raise FacelessError("this scene names no person or place: type what to look for")
        used = set(tried) | {t for k, v in scenes.items() if k != scene_id
                             for t in v.get("tried", [])[-1:]}
        for ent in wanted:
            # words you type yourself need no tie to the script: you judge the result
            ctx = None if action == "search" else vocab
            if action == "photo" and ent == subject:
                found = subject_candidates(sc, ent, article, subject_pool(s, ent, article), used)
                words = specific(sc.narration)
            else:
                found, words = _candidates(s, sc, ent, article, used, {}, ctx), set()
            e = _entry(s, db, sc, ent, found, tried, died, words)
            if e:
                scenes[scene_id] = {**e, **base}
                break
        else:
            raise FacelessError(f"no other free photo names “{wanted[0]}”")
    else:
        raise FacelessError("photo videos show real photos only: use another photo, a search, "
                            "your own upload, or remove the photo")
    save(paths, scenes)


# --------------------------------------------------------------------- scenes
def scene_props(s: Any, db: Any, scene_id: str, entry: dict) -> tuple[dict, LibraryAsset]:
    """ImageReveal props + library asset of one choice."""
    a = library.get_asset(db, entry["library_id"])
    w, h, _ = media.media_dims(s.library_dir / a.path)
    frame = (s.render.width, s.render.height)
    full = bool(w and h) and commons.sharp_enough(w, h, 1.15, frame) and \
        0.75 <= (w / h) / (frame[0] / frame[1]) <= 1.35
    credit = a.attribution or (f"Photo: {a.creator}, {a.license}" if a.creator else a.license)
    return {"src": f"media/{scene_id}-{a.sha256[:12]}.jpg", "credit": credit[:140],
            "caption": entry.get("label", "")[:100], "layout": "full" if full else "print",
            "width": w or 0, "height": h or 0, "highlight": entry.get("highlight")}, a


def images(s: Any, db: Any, entries: dict[str, dict]
           ) -> tuple[dict[str, dict], dict[str, SceneAsset]]:
    """(props per scene for the planner, manifest asset per scene)."""
    props, assets = {}, {}
    for sid, e in entries.items():
        if e.get("off"):
            continue
        p, a = scene_props(s, db, sid, e)
        props[sid] = p
        asset = _from_library(a, sid, s.library_dir, "photo chosen by you" if e.get("manual")
                              else f"photo names “{e.get('entity', '')}”", [])
        asset.template = "ImageReveal"
        assets[sid] = asset
    return props, assets
