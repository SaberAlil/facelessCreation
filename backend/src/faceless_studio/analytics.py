"""Analytics snapshots and revenue records (master prompt V2 §26, §29).

- Observations are imported manually (CSV or JSON exported from YouTube Studio / TikTok
  analytics) until an authorized API connection exists. Nothing is fabricated: a metric
  that is not in the file is stored as null ("unavailable").
- Snapshots are history: a new observation never overwrites an older one, and the same
  observation imported twice is skipped (unique platform + video + time + period).
- Imports are all-or-nothing: one invalid row rejects the file with every problem listed.
- Lifetime metrics are cumulative: totals use the latest lifetime snapshot of each video,
  never the sum of snapshots. Revenue in different currencies is never added together.
- Platform metrics with different definitions (YouTube "views" vs TikTok "video views",
  "engaged views") are kept per platform; reports do not merge them.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, datetime
from typing import Any

from .util import ValidationFailed, utcnow

PLATFORMS = ("youtube", "tiktok")
PERIODS = ("lifetime", "day", "range")
# name → (type, minimum, maximum)
METRICS: dict[str, tuple[type, float, float | None]] = {
    "views": (int, 0, None), "engaged_views": (int, 0, None), "impressions": (int, 0, None),
    "ctr_percent": (float, 0, 100), "avg_view_duration_s": (float, 0, None),
    "avg_percent_viewed": (float, 0, 1000), "completion_rate_percent": (float, 0, 100),
    "stayed_to_watch_percent": (float, 0, 100), "watch_time_hours": (float, 0, None),
    "likes": (int, 0, None), "comments": (int, 0, None), "shares": (int, 0, None),
    "saves": (int, 0, None), "subscribers_gained": (int, None, None),  # may be negative
    "followers_gained": (int, None, None), "returning_viewers": (int, 0, None),
    "revenue": (float, None, None), "rpm": (float, 0, None),
}
REQUIRED = ("platform", "remote_id", "observed_at", "period")
OPTIONAL = ("job_id", "period_start", "period_end", "currency")


def _ts(value: str, field: str) -> str:
    try:
        d = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as e:
        raise ValueError(f"{field}: not an ISO timestamp ({value!r})") from e
    if d.tzinfo is None:
        raise ValueError(f"{field}: needs a timezone (e.g. 2026-12-03T10:00:00+01:00)")
    return d.astimezone(UTC).isoformat(timespec="seconds")  # one form per instant


def _date(value: str, field: str) -> str:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
        raise ValueError(f"{field}: use YYYY-MM-DD")
    return value


def validate_row(raw: dict[str, Any]) -> dict[str, Any]:
    row = {str(k).strip(): (v.strip() if isinstance(v, str) else v) for k, v in raw.items()}
    unknown = set(row) - set(REQUIRED) - set(OPTIONAL) - set(METRICS)
    if unknown:
        raise ValueError(f"unknown columns: {', '.join(sorted(unknown))}")
    for k in REQUIRED:
        if row.get(k) in (None, ""):
            raise ValueError(f"{k} is required")
    if row["platform"] not in PLATFORMS:
        raise ValueError(f"platform must be one of {PLATFORMS}")
    if row["period"] not in PERIODS:
        raise ValueError(f"period must be one of {PERIODS}")
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,64}", str(row["remote_id"])):
        raise ValueError("remote_id: the platform's video id (letters, digits, - and _)")
    out: dict[str, Any] = {"platform": row["platform"], "remote_id": str(row["remote_id"]),
                           "observed_at": _ts(str(row["observed_at"]), "observed_at"),
                           "period": row["period"], "job_id": row.get("job_id") or None,
                           # "" not NULL: SQLite treats NULLs as distinct in UNIQUE
                           "period_start": "", "period_end": ""}
    if row["period"] in ("day", "range"):
        out["period_start"] = _date(str(row.get("period_start") or ""), "period_start")
        out["period_end"] = _date(str(row.get("period_end") or ""), "period_end")
        if out["period_end"] < out["period_start"]:
            raise ValueError("period_end is before period_start")
        if row["period"] == "day" and out["period_start"] != out["period_end"]:
            raise ValueError("a day period starts and ends on the same date")
    metrics: dict[str, Any] = {}
    for name, (typ, lo, hi) in METRICS.items():
        v = row.get(name)
        if v in (None, ""):
            metrics[name] = None  # unavailable, not zero
            continue
        try:
            num = typ(float(v)) if typ is int else float(v)
        except (TypeError, ValueError) as e:
            raise ValueError(f"{name}: not a number ({v!r})") from e
        if typ is int and float(v) != int(float(v)):
            raise ValueError(f"{name}: must be a whole number")
        if (lo is not None and num < lo) or (hi is not None and num > hi):
            raise ValueError(f"{name}: {num} out of range")
        metrics[name] = num
    cur = (row.get("currency") or "").upper()
    if (metrics["revenue"] is not None or metrics["rpm"] is not None) and \
            not re.fullmatch(r"[A-Z]{3}", cur):
        raise ValueError("revenue/rpm need a 3-letter currency (EUR, USD…)")
    metrics["currency"] = cur or None
    out["metrics"] = metrics
    return out


def parse_file(name: str, data: bytes) -> list[dict[str, Any]]:
    text = data.decode("utf-8-sig")
    if name.lower().endswith(".json"):
        obj = json.loads(text)
        rows = obj.get("snapshots") if isinstance(obj, dict) else obj
        if not isinstance(rows, list):
            raise ValidationFailed("JSON must be a list of rows or {\"snapshots\": [...]}")
        return rows
    if name.lower().endswith(".csv"):
        return list(csv.DictReader(io.StringIO(text)))
    raise ValidationFailed("upload a .csv or .json file")


def import_rows(db: Any, rows: list[dict[str, Any]], source: str) -> dict[str, Any]:
    """Validate every row first; insert nothing if any row is invalid."""
    good, errors = [], []
    for i, r in enumerate(rows, start=1):
        try:
            good.append(validate_row(r))
        except ValueError as e:
            errors.append(f"row {i}: {e}")
    if errors:
        raise ValidationFailed(f"{len(errors)} invalid row(s), nothing imported:\n" +
                               "\n".join(errors[:30]))
    inserted = dup = 0
    now = utcnow()
    with db.connect() as c:
        for g in good:
            job = g["job_id"] or (lambda r: r[0] if r else None)(c.execute(
                "SELECT job_id FROM publications WHERE remote_id = ? AND platform = ?",
                (g["remote_id"], g["platform"])).fetchone())
            cur = c.execute(
                "INSERT OR IGNORE INTO analytics_snapshots(platform, remote_id, job_id, "
                "observed_at, period, period_start, period_end, metrics, source, imported) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (g["platform"], g["remote_id"], job, g["observed_at"], g["period"],
                 g["period_start"], g["period_end"], json.dumps(g["metrics"]), source, now))
            if cur.rowcount:
                inserted += 1
            else:
                dup += 1
    return {"inserted": inserted, "duplicates_skipped": dup, "rows": len(rows)}


def snapshots(db: Any, platform: str | None = None, remote_id: str | None = None,
              limit: int = 500) -> list[dict]:
    q, args = "SELECT * FROM analytics_snapshots WHERE 1=1", []
    if platform:
        q += " AND platform = ?"
        args.append(platform)
    if remote_id:
        q += " AND remote_id = ?"
        args.append(remote_id)
    q += " ORDER BY observed_at DESC LIMIT ?"
    args.append(limit)
    rows = db.all(q, tuple(args))
    for r in rows:
        r["metrics"] = json.loads(r["metrics"])
    return rows


def latest_lifetime(db: Any, platform: str) -> list[dict]:
    """The newest lifetime snapshot of each video (cumulative metrics: never summed)."""
    rows = db.all("SELECT s.* FROM analytics_snapshots s JOIN (SELECT remote_id, "
                  "MAX(observed_at) AS t FROM analytics_snapshots WHERE platform = ? AND "
                  "period = 'lifetime' GROUP BY remote_id) l ON s.remote_id = l.remote_id "
                  "AND s.observed_at = l.t WHERE s.platform = ? AND s.period = 'lifetime'",
                  (platform, platform))
    for r in rows:
        r["metrics"] = json.loads(r["metrics"])
    return rows


def summary(db: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for plat in PLATFORMS:
        latest = latest_lifetime(db, plat)
        totals: dict[str, Any] = {}
        for name in ("views", "likes", "comments", "shares", "watch_time_hours",
                     "subscribers_gained", "followers_gained"):
            vals = [r["metrics"].get(name) for r in latest if r["metrics"].get(name) is not None]
            totals[name] = sum(vals) if vals else None  # None = no data, not zero
        out[plat] = {"videos_with_data": len(latest), "totals_latest_lifetime": totals,
                     "best": sorted(({"remote_id": r["remote_id"], "job_id": r["job_id"],
                                      "views": r["metrics"].get("views")} for r in latest
                                     if r["metrics"].get("views") is not None),
                                    key=lambda x: -x["views"])[:5]}
    return out


# ------------------------------------------------------------------ revenue
REVENUE_SOURCES = ("youtube", "tiktok", "affiliate", "sponsorship", "digital_product",
                   "membership", "other")


def add_revenue(db: Any, kind: str, source: str, period_start: str, period_end: str,
                amount: float, currency: str, note: str = "") -> dict:
    if kind not in ("actual", "forecast"):
        raise ValidationFailed("kind is 'actual' or 'forecast'")
    if source not in REVENUE_SOURCES:
        raise ValidationFailed(f"source must be one of {REVENUE_SOURCES}")
    try:
        _date(period_start, "period_start")
        _date(period_end, "period_end")
    except ValueError as e:
        raise ValidationFailed(str(e)) from e
    if period_end < period_start:
        raise ValidationFailed("period_end is before period_start")
    if not re.fullmatch(r"[A-Z]{3}", currency.upper()):
        raise ValidationFailed("currency: 3 letters (EUR, USD…)")
    if amount != amount or amount in (float("inf"), float("-inf")):
        raise ValidationFailed("amount must be a number")
    db.execute("INSERT INTO revenue_records(kind, source, period_start, period_end, amount, "
               "currency, note, created) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(kind, source, "
               "period_start, period_end, currency) DO UPDATE SET amount = excluded.amount, "
               "note = excluded.note", (kind, source, period_start, period_end, float(amount),
                                        currency.upper(), note, utcnow()))
    return {"saved": True}


def revenue_summary(db: Any) -> dict[str, Any]:
    """Actual revenue per currency and source (reporting periods are separate records, so
    they add up); forecasts are listed apart and never mixed into actual income."""
    rows = db.all("SELECT * FROM revenue_records ORDER BY period_start")
    actual: dict[str, dict[str, float]] = {}
    for r in rows:
        if r["kind"] == "actual":
            actual.setdefault(r["currency"], {}).setdefault(r["source"], 0.0)
            actual[r["currency"]][r["source"]] += r["amount"]
    overlaps = []
    acts = [r for r in rows if r["kind"] == "actual"]
    for i, a in enumerate(acts):
        for b in acts[i + 1:]:
            if a["source"] == b["source"] and a["currency"] == b["currency"] and \
                    a["period_start"] <= b["period_end"] and b["period_start"] <= a["period_end"]:
                overlaps.append(f"{a['source']} {a['period_start']}..{a['period_end']} overlaps "
                                f"{b['period_start']}..{b['period_end']}")
    return {"actual_by_currency": actual, "records": rows,
            "forecasts": [r for r in rows if r["kind"] == "forecast"],
            "warnings": [f"overlapping periods (double counting?): {o}" for o in overlaps]}
