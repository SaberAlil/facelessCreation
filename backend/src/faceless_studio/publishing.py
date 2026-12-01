"""Publication queue (master prompt V2 §25). Dry-run by default; never two uploads of
the same artifact; ambiguous outcomes are checked, never retried blindly.

Modes per publication:
- ``dry_run``: validate everything a real upload needs (file and hash, metadata limits,
  thumbnail, schedule) — nothing leaves the machine.
- ``manual``: the owner uploads (TikTok always, until an audited Content Posting API app
  is available; YouTube until OAuth is set up) and records the URL here.
- ``live``: only with ``fivew.publish_enabled`` in the settings **and** the owner's
  explicit authorization switch **and** stored OAuth credentials. The YouTube adapter is
  not implemented yet (needs the owner's Google Cloud OAuth client): it refuses cleanly.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import urlparse

from .util import GateError, NotFoundError, ValidationFailed, sha256_file, utcnow

PLATFORMS = ("youtube", "tiktok")
PLATFORM_HOSTS = {"youtube": ("youtube.com", "youtu.be"), "tiktok": ("tiktok.com",)}


def _log(row: dict, msg: str) -> str:
    items = json.loads(row.get("log") or "[]")
    items.append({"ts": utcnow(), "msg": msg})
    return json.dumps(items[-50:])


def get(db, pub_id: str) -> dict:
    row = db.one("SELECT * FROM publications WHERE id = ?", (pub_id,))
    if not row:
        raise NotFoundError(f"no publication {pub_id}")
    row["log"] = json.loads(row["log"] or "[]")
    return row


def list_all(db, status: str | None = None, limit: int = 200) -> list[dict]:
    if status:
        rows = db.all("SELECT * FROM publications WHERE status = ? ORDER BY scheduled_utc "
                      "LIMIT ?", (status, limit))
    else:
        rows = db.all("SELECT * FROM publications ORDER BY scheduled_utc DESC LIMIT ?",
                      (limit,))
    for r in rows:
        r["log"] = json.loads(r["log"] or "[]")
    return rows


def plan(pl: Any, job_id: str) -> list[dict]:
    """Publication rows for an exported job that passed QA: YouTube (Short or long) and,
    for Shorts, TikTok (manual). Idempotent: one row per platform and video file."""
    from .schedule import slot_for
    if pl.refresh(job_id).value != "EXPORTED":
        raise GateError("only exported videos can be scheduled", hint=f"faceless export {job_id}")
    from . import qa
    rep = qa.load(pl, job_id)
    if not rep or rep["overall"] == "blocked":
        raise GateError("QA has not passed for this video (run 'faceless qa JOB')")
    p = pl.paths(job_id)
    sha = sha256_file(p.final)
    shape = pl.shape(job_id)
    tid = pl.topic_id(job_id)
    job = pl.studio.job_input(job_id)
    when = None
    if tid and job.date:
        cat = ((job.calendar_ref or {}).get("extra") or {}).get("W", "WHY")
        when = slot_for(pl.s, date.fromisoformat(job.date), cat, shape)
    platforms = ["youtube"] if shape == "long" else ["youtube", "tiktok"]
    out = []
    now = utcnow()
    for plat in platforms:
        key = f"{plat}:{sha}"
        row = pl.studio.db.one("SELECT id FROM publications WHERE idempotency_key = ?", (key,))
        if row:
            out.append(get(pl.studio.db, row["id"]))
            continue
        mode = "manual" if plat == "tiktok" else "dry_run"
        pid = f"pub-{uuid.uuid4().hex[:12]}"
        pl.studio.db.execute(
            "INSERT INTO publications(id, job_id, topic_id, platform, scheduled_utc, status, "
            "mode, artifact_sha256, idempotency_key, log, created, updated) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (pid, job_id, tid, plat, when, "planned", mode, sha, key,
             json.dumps([{"ts": now, "msg": f"planned ({mode})"}]), now, now))
        out.append(get(pl.studio.db, pid))
    return out


def validate(pl: Any, pub: dict, now: datetime | None = None) -> list[str]:
    """Everything an upload needs, checked locally (the dry run)."""
    from .export import CAPTION_MAX, YOUTUBE_DESCRIPTION_MAX_BYTES, YOUTUBE_TITLE_MAX
    probs = []
    p = pl.paths(pub["job_id"])
    if not p.final.is_file() or sha256_file(p.final) != pub["artifact_sha256"]:
        probs.append("the video file changed since it was planned (re-plan after approval)")
    if pl.refresh(pub["job_id"]).value != "EXPORTED":
        probs.append("the video is no longer exported/approved")
    d = p.export_dir
    if pub["platform"] == "youtube":
        title = (d / "youtube-title.txt")
        desc = (d / "youtube.txt")
        if not title.is_file() or not desc.is_file():
            probs.append("YouTube title/description missing")
        else:
            t = title.read_text(encoding="utf-8").strip()
            if not t or len(t) > YOUTUBE_TITLE_MAX:
                probs.append(f"title must be 1-{YOUTUBE_TITLE_MAX} characters")
            if len(desc.read_bytes()) > YOUTUBE_DESCRIPTION_MAX_BYTES:
                probs.append("description over 5000 bytes")
        if pl.shape(pub["job_id"]) == "long":
            th = d / f"{pub['job_id']}-thumbnail.jpg"
            if not th.is_file() or th.stat().st_size > 2 * 1024 * 1024:
                probs.append("long video needs a thumbnail under 2 MB")
    else:
        cap = d / "tiktok.txt"
        if not cap.is_file() or len(cap.read_text(encoding="utf-8")) > CAPTION_MAX:
            probs.append(f"TikTok caption missing or over {CAPTION_MAX} characters")
    if pub["scheduled_utc"]:
        when = datetime.fromisoformat(pub["scheduled_utc"])
        if when.tzinfo is None:
            probs.append("scheduled time has no timezone")
        elif when < (now or datetime.now(UTC)):
            probs.append("scheduled time has passed (missed slot: reschedule it)")
    from . import qa
    rep = qa.load(pl, pub["job_id"])
    if not rep or rep["overall"] == "blocked":
        probs.append("QA not passed")
    return probs


def _set(db, pub: dict, msg: str, **fields: Any) -> dict:
    fields["updated"] = utcnow()
    fields["log"] = _log({"log": json.dumps(pub["log"])}, msg)
    sets = ", ".join(f"{k} = ?" for k in fields)
    db.execute(f"UPDATE publications SET {sets} WHERE id = ?",  # noqa: S608 (fixed keys)
               (*fields.values(), pub["id"]))
    return get(db, pub["id"])


def run(pl: Any, pub_id: str, queue: Any = None, now: datetime | None = None) -> dict:
    """Process one publication according to its mode (see module doc)."""
    db = pl.studio.db
    pub = get(db, pub_id)
    if queue is not None and queue.stopped:
        raise GateError("emergency stop is on: publishing is halted")
    if pub["status"] in ("uploaded", "published", "cancelled"):
        return pub  # idempotent: never upload twice
    if pub["status"] in ("uploading", "needs_check"):
        raise GateError("a previous upload attempt has an unknown outcome: check the "
                        "platform and record the result before anything else")
    probs = validate(pl, pub, now)
    if probs:
        return _set(db, pub, "validation failed: " + "; ".join(probs), status="failed",
                    error="; ".join(probs))
    if pub["mode"] == "dry_run":
        return _set(db, pub, "dry run passed: nothing was uploaded", status="validated",
                    error=None)
    if pub["mode"] == "manual":
        return _set(db, pub, "ready for manual upload: post it, then record the URL",
                    status="manual", error=None)
    # live
    authorized = queue is not None and queue.control("publish_authorized") == "1"
    if not (pl.s.fivew.publish_enabled and authorized):
        raise GateError("live publishing needs fivew.publish_enabled in the settings and the "
                        "owner's authorization switch in the Publishing center")
    _set(db, pub, "upload started", status="uploading", attempts=pub["attempts"] + 1)
    try:
        remote_id, url = upload_live(pl, get(db, pub_id))
    except Exception as e:
        # the request may or may not have reached the platform: never retry blindly
        _set(db, get(db, pub_id), f"outcome unknown: {e}", status="needs_check",
             error=str(e)[:500])
        raise
    return _set(db, get(db, pub_id), "uploaded", status="uploaded", remote_id=remote_id,
                url=url, error=None)


def upload_live(pl: Any, pub: dict) -> tuple[str, str]:
    """Official API uploads. Not available yet: needs the owner's OAuth client and an
    authorized account (YouTube Data API v3 videos.insert, resumable); TikTok's Content
    Posting API needs an audited app for public posts. See docs/PUBLISHING_SETUP.md."""
    raise GateError(f"live {pub['platform']} upload is not set up (OAuth credentials and "
                    "platform approval are needed): use manual mode",
                    hint="docs/PUBLISHING_SETUP.md")


def record_manual(pl: Any, pub_id: str, url: str, remote_id: str = "") -> dict:
    """The owner uploaded it: store the public URL (and the platform's video id)."""
    db = pl.studio.db
    pub = get(db, pub_id)
    u = urlparse(url.strip())
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    if u.scheme != "https" or not any(host == h or host.endswith("." + h)
                                      for h in PLATFORM_HOSTS[pub["platform"]]):
        raise ValidationFailed(f"give the https {pub['platform']} URL of the post")
    other = db.one("SELECT id FROM publications WHERE url = ? AND id != ?", (url, pub_id))
    if other:
        raise ValidationFailed(f"this URL is already recorded for {other['id']}")
    return _set(db, pub, "published manually (recorded by the owner)", status="published",
                url=url.strip(), remote_id=remote_id.strip() or None, error=None)


def resolve_check(pl: Any, pub_id: str, uploaded: bool, url: str = "",
                  remote_id: str = "") -> dict:
    """After an unknown outcome the owner looked at the platform: it is there (record it)
    or it is not (the publication may run again)."""
    db = pl.studio.db
    pub = get(db, pub_id)
    if pub["status"] not in ("needs_check", "uploading"):
        raise GateError("nothing to resolve")
    if uploaded:
        return record_manual(pl, pub_id, url, remote_id)
    return _set(db, pub, "owner confirmed: not uploaded", status="planned", error=None)


def reschedule(pl: Any, pub_id: str, when_utc: str) -> dict:
    db = pl.studio.db
    pub = get(db, pub_id)
    when = datetime.fromisoformat(when_utc)
    if when.tzinfo is None:
        raise ValidationFailed("give the time with a timezone (e.g. 2026-12-03T08:00+00:00)")
    if pub["status"] in ("uploading", "uploaded", "published", "needs_check"):
        raise GateError(f"cannot reschedule a {pub['status']} publication")
    return _set(db, pub, f"rescheduled to {when.isoformat()}",
                scheduled_utc=when.astimezone(UTC).isoformat(timespec="minutes"),
                status="planned", error=None)


def missed(pl: Any, now: datetime | None = None) -> list[dict]:
    """Planned slots whose time passed (outage, review not finished). Never published
    automatically: the owner reschedules or cancels them."""
    t = (now or datetime.now(UTC)).isoformat(timespec="minutes")
    return [r for r in list_all(pl.studio.db) if r["scheduled_utc"] and
            r["scheduled_utc"] < t and r["status"] in ("planned", "validated", "failed")]


def reconcile(pl: Any) -> list[str]:
    """At startup: an upload that was in progress when the app stopped has an unknown
    outcome → needs_check (the owner verifies on the platform)."""
    out = []
    for r in pl.studio.db.all("SELECT * FROM publications WHERE status = 'uploading'"):
        r["log"] = json.loads(r["log"] or "[]")
        _set(pl.studio.db, r, "app restarted during upload: outcome unknown",
             status="needs_check")
        out.append(r["id"])
    return out


def connection_status(pl: Any) -> dict:
    tokens = pl.s.data_dir / "secrets"
    return {
        "publish_enabled_in_settings": pl.s.fivew.publish_enabled,
        "youtube": {"connected": (tokens / "youtube-token.json").is_file(),
                    "mode": "manual export (OAuth not set up)"},
        "tiktok": {"connected": False,
                   "mode": "manual export (Content Posting API needs an audited app)"},
    }
