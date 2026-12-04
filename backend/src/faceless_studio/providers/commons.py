"""Real photos from Wikimedia Commons (free API, no key).

Only photos whose license allows commercial use without share-alike are accepted
(public domain, CC0, CC BY): share-alike licenses could require licensing the whole
video the same way. Photographer and license are recorded; CC BY photos are credited in
the export's post descriptions. Uses urllib: Wikimedia's bot filter rejects httpx.
"""

from __future__ import annotations

import contextvars
import html
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from ..util import FacelessError, atomic_write_bytes

log = logging.getLogger("faceless")

API = "https://commons.wikimedia.org/w/api.php"
UA = "FacelessStudio/0.1 (local research helper)"
MAX_BYTES = 25 * 1024 * 1024
# Files that are rarely useful as a documentary background
SKIP_TITLE = re.compile(r"\b(logo|icon|map|diagram|chart|graph|flag|coat of arms|seal|"
                        r"signature|screenshot|svg|plan|drawing|scheme|infographic|wordmark|"
                        r"emblem|locator|banner|stamp|scan|document|page \d+)\b", re.I)
MAX_ASPECT = 2.5  # panoramas and thin strips crop badly to 9:16
# Wikimedia serves fixed thumbnail widths; 3840 keeps landscape photos tall enough for
# a sharp 1080x1920 crop with close-ups (smaller originals come in full size)
THUMB_WIDTH = 3840
FRAME = (1080, 1920)
# the frame of the video being made (pipeline sets it per job: long videos are 1920x1080)
VIDEO_FRAME: contextvars.ContextVar[tuple[int, int]] = contextvars.ContextVar(
    "video_frame", default=FRAME)


@dataclass
class CommonsPhoto:
    title: str
    page_url: str
    image_url: str  # scaled rendition, ~1600 px
    width: int
    height: int
    license: str
    license_url: str
    artist: str
    attribution_required: bool
    description: str
    year: str = ""  # when it was taken (DateTimeOriginal), not uploaded


def _get(params: dict, timeout: float = 25.0) -> dict:
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}",  # noqa: S310
                                 headers={"User-Agent": UA})
    for attempt in range(3):
        time.sleep(0.4)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed host)
                return json.loads(r.read(5_000_000))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(min(30.0, float(e.headers.get("Retry-After") or 8)))
                continue
            raise FacelessError(f"Wikimedia Commons request failed: HTTP {e.code}") from e
        except OSError as e:
            raise FacelessError(f"Wikimedia Commons request failed: {e}") from e
    raise FacelessError("Wikimedia Commons rate limit")


def _plain(value: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def license_ok(short: str, allowed: list[str]) -> bool:
    """Commercial use without share-alike: PD, CC0, CC BY (any version/jurisdiction)."""
    s = short.lower().strip()
    if re.search(r"(\b|-)(sa|nc|nd)\b|gfdl|non-free|fair use", s):
        return False  # share-alike, non-commercial, no-derivatives, GFDL
    return any(s == a or s.startswith(a) for a in allowed)


def sharp_enough(w: int, h: int, max_upscale: float,
                 frame: tuple[int, int] | None = None) -> bool:
    """The picture covers the video frame (``frame``, else the current video's) without
    being enlarged more than ``max_upscale`` times (0 = no check)."""
    fw, fh = frame or VIDEO_FRAME.get()
    return not max_upscale or (w > 0 and h > 0 and max(fw / w, fh / h) <= max_upscale)


def search(query: str, allowed: list[str], min_width: int = 900, limit: int = 12,
           exclude: set[str] | None = None, max_upscale: float = 0) -> list[CommonsPhoto]:
    """Photos for a query, best first, filtered by license, size and type."""
    data = _get({"action": "query", "format": "json", "generator": "search",
                 "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6,
                 "gsrlimit": max(limit * 2, 20), "prop": "imageinfo",
                 "iiprop": "url|size|mime|extmetadata", "iiurlwidth": THUMB_WIDTH})
    pages = sorted(data.get("query", {}).get("pages", {}).values(),
                   key=lambda p: p.get("index", 999))
    out: list[CommonsPhoto] = []
    for p in pages:
        if exclude and p.get("title", "") in exclude:
            continue
        photo = _parse(p, allowed, min_width, max_upscale)
        if photo:
            out.append(photo)
        if len(out) >= limit:
            break
    return out


def _parse(p: dict, allowed: list[str], min_width: int, max_upscale: float = 0
           ) -> CommonsPhoto | None:
    """A Commons file page as a usable photo, or None (wrong type, size, shape, license)."""
    title = p.get("title", "")
    if not title or SKIP_TITLE.search(title):
        return None
    info = (p.get("imageinfo") or [{}])[0]
    if info.get("mime") not in ("image/jpeg", "image/png"):
        return None
    w, h = int(info.get("width") or 0), int(info.get("height") or 0)
    if max(w, h) < min_width or min(w, h) == 0 or max(w, h) / min(w, h) > MAX_ASPECT:
        return None
    if not sharp_enough(w, h, max_upscale):
        return None
    meta = info.get("extmetadata") or {}
    if "personality" in _plain((meta.get("Restrictions") or {}).get("value", "")).lower():
        return None  # Commons warns: the people shown have personality rights
    short = _plain((meta.get("LicenseShortName") or {}).get("value", ""))
    if not license_ok(short, allowed):
        return None
    taken = re.search(r"\b(1[89]\d{2}|20\d{2})\b",
                      _plain((meta.get("DateTimeOriginal") or {}).get("value", "")))
    artist = _plain((meta.get("Artist") or {}).get("value", "")) or "Unknown author"
    attr_req = (meta.get("AttributionRequired") or {}).get("value", "true") == "true" \
        and not short.lower().startswith(("public domain", "pd", "cc0"))
    return CommonsPhoto(
        title=title, page_url=info.get("descriptionurl") or
        f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}",
        image_url=info.get("thumburl") or info.get("url"), width=w, height=h,
        license=short, license_url=(meta.get("LicenseUrl") or {}).get("value", ""),
        artist=artist[:200], attribution_required=attr_req,
        description=_plain((meta.get("ImageDescription") or {}).get("value", ""))[:300],
        year=taken.group(1) if taken else "")


def file_photo(title: str, allowed: list[str], min_width: int = 900) -> CommonsPhoto | None:
    """One file by its name ("File:…"), under the same rules as a search. Its image is the
    largest standard thumbnail up to 1920 px, which Wikimedia prefers to the original."""
    def ask(width: int) -> CommonsPhoto | None:
        data = _get({"action": "query", "format": "json", "prop": "imageinfo", "titles": title,
                     "iiprop": "url|size|mime|extmetadata", "iiurlwidth": width})
        return _parse(next(iter(data.get("query", {}).get("pages", {}).values()), {}),
                      allowed, min_width)
    p = ask(1920)
    if p and p.width <= 1920:
        small = next((w for w in (1280, 960, 500) if w < p.width), 0)
        p = ask(small) if small else p
    return p


def article_photos(url: str, allowed: list[str], min_width: int = 900,
                   max_upscale: float = 0) -> list[CommonsPhoto]:
    """Free photos shown in a Wikipedia article (lead image first).

    Only files hosted on Wikimedia Commons are used, so every license is read from Commons
    and checked with the same rule as search(); files uploaded to Wikipedia itself (often
    non-free logos and covers) are skipped.
    """
    from ..research import _wiki_get
    parts = urllib.parse.urlparse(url)
    host = parts.hostname or ""
    if not re.fullmatch(r"[a-z-]{2,12}\.wikipedia\.org", host) or "/wiki/" not in parts.path:
        return []
    title = urllib.parse.unquote(parts.path.split("/wiki/", 1)[1]).replace("_", " ")
    data = _wiki_get({"action": "query", "format": "json", "titles": title, "redirects": 1,
                      "prop": "images|pageimages", "imlimit": "max", "piprop": "name"}, 20,
                     api=f"https://{host}/w/api.php")
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    lead = page.get("pageimage")
    # Icons and diagrams (SVG, GIF) are dropped by name before asking Commons
    files = [i["title"] for i in page.get("images", [])
             if i.get("title", "").lower().endswith((".jpg", ".jpeg", ".png"))]
    if lead:
        lead_title = f"File:{lead.replace('_', ' ')}"
        files = [lead_title] + [f for f in files if f.split(":", 1)[-1] != lead_title[5:]]
    out: list[CommonsPhoto] = []
    for i in range(0, min(len(files), 200), 50):
        info = _get({"action": "query", "format": "json", "prop": "imageinfo",
                     "titles": "|".join("File:" + f.split(":", 1)[-1] for f in files[i:i + 50]),
                     "iiprop": "url|size|mime|extmetadata", "iiurlwidth": THUMB_WIDTH})
        found = {p.get("title"): p for p in info.get("query", {}).get("pages", {}).values()
                 if "missing" not in p}
        for f in files[i:i + 50]:
            photo = _parse(found.get("File:" + f.split(":", 1)[-1], {}), allowed, min_width,
                           max_upscale)
            if photo:
                out.append(photo)
    return out


def download(photo: CommonsPhoto, dest: Path) -> Path:
    host = urllib.parse.urlparse(photo.image_url).hostname or ""
    if host not in ("upload.wikimedia.org", "thumb.wikimedia.org"):
        raise FacelessError(f"unexpected image host {host}")
    req = urllib.request.Request(photo.image_url, headers={"User-Agent": UA})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 (fixed host)
            data = r.read(MAX_BYTES + 1)
    except OSError as e:
        raise FacelessError(f"photo download failed: {e}") from e
    if len(data) > MAX_BYTES:
        raise FacelessError("photo larger than 25 MB")
    atomic_write_bytes(dest, data)
    return dest


def attribution(photo: CommonsPhoto) -> str:
    return f"Photo: {photo.artist}, {photo.license}, via Wikimedia Commons"
