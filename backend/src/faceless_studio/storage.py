"""Storage guard, forecast, safe cleanup and backup (master prompt V2 §9.6, §24).

Rules:
- Work never starts when it would leave less than ``studio.min_free_gb`` free.
- Cleanup only removes *regenerable* files: temporary work folders, previews of exported
  videos, rejected thumbnail attempts, old thumbnail versions and expired cached source
  texts. Final masters, approved outputs, research, scripts, user assets and the database
  are never deleted here. Jobs with an active task are skipped. Default is a dry run.
- Backups copy the SQLite database (online backup API), the settings and the topic plan
  into a timestamped folder; media files are not included (they are reproducible or the
  owner's own exports).
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import Settings
from .util import GateError, utcnow, write_json

GB = 1024 ** 3


def _tree_size(path: Path) -> int:
    total = 0
    if path.is_file():
        return path.stat().st_size
    for root, _dirs, files in os.walk(path):
        for f in files:
            fp = Path(root) / f
            try:
                if not fp.is_symlink():
                    total += fp.stat().st_size
            except OSError:
                pass
    return total


def disk(s: Settings) -> dict[str, Any]:
    """Free/used space of the data disk and what each data folder takes."""
    s.data_dir.mkdir(parents=True, exist_ok=True)
    du = shutil.disk_usage(s.data_dir)
    folders = {name: _tree_size(s.data_dir / name) for name in
               ("jobs", "cache", "library", "db", "thumbnails", "backups")
               if (s.data_dir / name).exists()}
    return {"total_bytes": du.total, "free_bytes": du.free, "used_bytes": du.used,
            "min_free_bytes": int(s.studio.min_free_gb * GB), "folders": folders,
            "ok": du.free >= s.studio.min_free_gb * GB}


def require_space(s: Settings, need_gb: float, what: str) -> None:
    """Refuse to start ``what`` if it would leave less than the configured minimum free."""
    free = shutil.disk_usage(s.data_dir).free
    if free - need_gb * GB < s.studio.min_free_gb * GB:
        raise GateError(
            f"not enough disk space for {what}: {free / GB:.1f} GB free, needs "
            f"{need_gb:.1f} GB plus the {s.studio.min_free_gb:.1f} GB safety margin",
            hint="faceless storage cleanup --apply (temporary files only), or free space "
                 "on the disk")


def pair_gb(s: Settings) -> float:
    return s.studio.short_job_gb + s.studio.long_job_gb


def forecast(s: Settings) -> dict[str, Any]:
    """How many more topic pairs fit, from measured job sizes (finished jobs) or the
    configured estimates when there are none yet."""
    sizes = []
    jobs = s.jobs_dir
    if jobs.is_dir():
        for j in jobs.iterdir():
            if (j / "render" / "final.mp4").is_file():
                sizes.append(_tree_size(j))
    measured = (sum(sizes) / len(sizes)) if sizes else None
    per_pair = 2 * measured if measured else pair_gb(s) * GB
    free = shutil.disk_usage(s.data_dir).free
    usable = max(0, free - s.studio.min_free_gb * GB)
    pairs = int(usable // per_pair) if per_pair else 0
    return {"measured_job_bytes": measured, "jobs_measured": len(sizes),
            "per_pair_bytes": per_pair, "usable_bytes": usable, "pairs_that_fit": pairs,
            "days_that_fit": pairs // 5,
            "reserve_days_wanted": s.studio.reserve_days,
            "reserve_possible": pairs // 5 >= s.studio.reserve_days}


@dataclass
class CleanupItem:
    path: str
    bytes: int
    reason: str


def cleanup(s: Settings, active_jobs: set[str] | None = None, apply: bool = False,
            exported_jobs: set[str] | None = None) -> dict[str, Any]:
    """Regenerable files that can go (dry run unless ``apply``). See module doc."""
    active = active_jobs or set()
    exported = exported_jobs or set()
    items: list[CleanupItem] = []

    def add(p: Path, reason: str) -> None:
        if p.exists():
            items.append(CleanupItem(str(p), _tree_size(p), reason))

    if s.jobs_dir.is_dir():
        for j in sorted(s.jobs_dir.iterdir()):
            if not j.is_dir() or j.name in active:
                continue
            for tmp in (".export.partial", ".thumbnails.new", "thumbnails.rejected",
                        "render/work", "render/.work", "thumbnails/.work",
                        "thumbnails/.public"):
                add(j / tmp, "temporary work folder")
            versions = j / "thumbnail_versions"
            if versions.is_dir():
                old = sorted(versions.iterdir())[:-s.studio.keep_thumbnail_versions]
                for v in old:
                    add(v, "old thumbnail version")
            if j.name in exported:
                add(j / "render" / "preview.mp4", "preview of an exported video")
    src_cache = s.cache_dir / "source_text"
    if src_cache.is_dir():
        limit = time.time() - s.studio.source_cache_days * 86400
        for f in src_cache.iterdir():
            if f.is_file() and f.stat().st_mtime < limit:
                add(f, f"cached source text older than {s.studio.source_cache_days} days")
    if apply:
        for it in items:
            p = Path(it.path)
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
    return {"applied": apply, "items": [it.__dict__ for it in items],
            "bytes": sum(it.bytes for it in items)}


def backups_dir(s: Settings) -> Path:
    return s.data_dir / "backups"


def backup(s: Settings, dest: Path | None = None) -> dict[str, Any]:
    """Consistent copy of the database (SQLite online backup), settings and topic plan."""
    stamp = utcnow().replace(":", "").replace("-", "")[:15]
    out = (dest or backups_dir(s)) / f"backup-{stamp}"
    out.mkdir(parents=True, exist_ok=False)
    os.chmod(out, 0o700)
    src = sqlite3.connect(s.db_path)
    try:
        dst = sqlite3.connect(out / "faceless.sqlite3")
        with dst:
            src.backup(dst)
        dst.close()
    finally:
        src.close()
    copied = ["faceless.sqlite3"]
    for rel in ("config/default.yaml", "config/local.yaml", s.fivew.topics_file):
        f = s.resolve(rel)
        if f.is_file():
            target = out / Path(rel).name
            shutil.copy2(f, target)
            copied.append(target.name)
    check = sqlite3.connect(out / "faceless.sqlite3")
    try:
        ok = check.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        check.close()
    info = {"created": utcnow(), "files": copied, "integrity_ok": ok,
            "restore": "stop the app, copy faceless.sqlite3 to data/db/, start the app"}
    write_json(out / "backup.json", info)
    return {"dir": str(out), **info}


def restore(s: Settings, backup_dir: Path) -> dict[str, Any]:
    """Put a backup's database back (the current one is kept as *.before-restore)."""
    src = backup_dir / "faceless.sqlite3"
    if not src.is_file():
        raise GateError(f"no faceless.sqlite3 in {backup_dir}")
    check = sqlite3.connect(src)
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise GateError("backup database failed its integrity check")
    finally:
        check.close()
    cur = s.db_path
    if cur.is_file():
        shutil.copy2(cur, cur.with_suffix(".sqlite3.before-restore"))
    for side in ("-wal", "-shm"):
        Path(str(cur) + side).unlink(missing_ok=True)
    shutil.copy2(src, cur)
    return {"restored": str(cur), "from": str(backup_dir)}
