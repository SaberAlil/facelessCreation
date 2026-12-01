"""Pexels stock videos and photos (official API, free key from PEXELS_API_KEY).

Downloads are bounded in size, limited to Pexels' own CDN hosts, and every file is
recorded with its page URL, creator and the Pexels License. Free to use; no paid calls.
Footage selection follows the approach of github.com/gyoridavid/short-video-maker (MIT):
vertical full-HD files, clips at least as long as the scene, no clip twice in a video.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from ..config import StockConfig
from ..util import FacelessError, ProviderUnavailable, tmp_path_for

log = logging.getLogger("faceless")

API = "https://api.pexels.com"
ALLOWED_DOWNLOAD_HOSTS = ("videos.pexels.com", "player.vimeo.com", "vod-progressive.akamaized.net",
                          "images.pexels.com")
PEXELS_LICENSE = "Pexels License"
PEXELS_LICENSE_URL = "https://www.pexels.com/license/"


class PexelsProvider:
    name = "pexels"

    def __init__(self, cfg: StockConfig, api_key: str | None = None,
                 transport: httpx.BaseTransport | None = None):
        key = api_key or os.environ.get("PEXELS_API_KEY")
        if not key:
            raise ProviderUnavailable("PEXELS_API_KEY is not set",
                                      hint="optional: create a free key at pexels.com/api "
                                      "and put it in .env")
        self.cfg = cfg
        self.client = httpx.Client(timeout=cfg.timeout_s, transport=transport,
                                   headers={"Authorization": key})

    def search(self, query: str, per_page: int = 6) -> list[dict]:
        """Videos for a query in the configured orientation (portrait for Shorts,
        landscape for long videos), in Pexels' relevance order."""
        params = {"query": query, "orientation": self.cfg.orientation, "per_page": per_page,
                  "size": "medium"}
        data = self._get(f"{API}/videos/search", params)
        land = self.cfg.orientation == "landscape"
        return [c for v in data.get("videos", []) if (c := self._candidate(v, land))]

    def search_photos(self, query: str, per_page: int = 15) -> list[dict]:
        """Photos for a query in the configured orientation (fallback when no video fits)."""
        params = {"query": query, "orientation": self.cfg.orientation, "per_page": per_page,
                  "size": "large"}
        out = []
        for p in self._get(f"{API}/v1/search", params).get("photos", []):
            src = (p.get("src") or {}).get("original")
            if not src or not p.get("width") or not p.get("height"):
                continue
            out.append({"id": p.get("id"), "page_url": p.get("url", ""),
                        "creator": p.get("photographer", ""),
                        "creator_url": p.get("photographer_url", ""), "width": p["width"],
                        "height": p["height"], "kind": "image", "description": p.get("alt", ""),
                        # Pexels resizes on request: 2880 px on the long side is plenty
                        "link": f"{src}?auto=compress&cs=tinysrgb&fit=max&"
                                f"{'w' if self.cfg.orientation == 'landscape' else 'h'}=2880",
                        "thumb": (p.get("src") or {}).get("medium", "")})
        return out

    def _get(self, url: str, params: dict) -> dict:
        for attempt in range(3):
            try:
                r = self.client.get(url, params=params)
            except httpx.HTTPError as e:
                if attempt == 2:
                    raise FacelessError(f"Pexels search failed: {e}") from e
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code == 429:
                reset = r.headers.get("X-Ratelimit-Reset")
                raise FacelessError("Pexels rate limit reached",
                                    hint=f"retry after reset ({reset})" if reset else None)
            if r.status_code in (401, 403):
                raise ProviderUnavailable("Pexels rejected the API key")
            r.raise_for_status()
            return r.json()
        return {}

    @staticmethod
    def _candidate(v: dict, landscape: bool = False) -> dict | None:
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"
                 and f.get("width") and f.get("height")]

        def long_side(f: dict) -> int:
            return f["width"] if landscape else f["height"]

        fits = [f for f in files if (f["width"] >= f["height"]) == landscape and
                long_side(f) <= 2560]
        pool = fits or files
        if not pool:
            return None
        # the file closest to 1920 px on the long side, preferring full HD or more
        best = min(pool, key=lambda f: (long_side(f) < 1920, abs(long_side(f) - 1920)))
        user = v.get("user") or {}
        return {"id": v.get("id"), "page_url": v.get("url", ""), "creator": user.get("name", ""),
                "creator_url": user.get("url", ""), "duration": v.get("duration"),
                "width": best["width"], "height": best["height"], "link": best["link"],
                "kind": "video", "thumb": v.get("image", "")}

    def download(self, cand: dict, dest: Path) -> Path:
        host = urlparse(cand["link"]).hostname or ""
        if urlparse(cand["link"]).scheme != "https" or not any(
                host == h or host.endswith("." + h) for h in ALLOWED_DOWNLOAD_HOSTS):
            raise FacelessError(f"refusing download from unexpected host {host}")
        limit = self.cfg.max_download_mb * 1024 * 1024
        tmp = tmp_path_for(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        try:
            with self.client.stream("GET", cand["link"], follow_redirects=True) as r:
                r.raise_for_status()
                final_host = r.url.host
                if not any(final_host == h or final_host.endswith("." + h)
                           for h in ALLOWED_DOWNLOAD_HOSTS):
                    raise FacelessError(f"download redirected to {final_host}")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_bytes(1 << 16):
                        size += len(chunk)
                        if size > limit:
                            raise FacelessError(f"download exceeds {self.cfg.max_download_mb} MB")
                        f.write(chunk)
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
        return dest
