"""Publishing slots in Europe/Rome time and the content reserve (master prompt V2 §22).

- Each category has a local slot (WHO 09:00 … WHY 21:00). The long video goes out at the
  slot, its Short ``studio.short_after_long_minutes`` later. Times are converted with
  zoneinfo, so daylight-saving changes are handled: a slot keeps its local wall time
  (09:00 is 08:00 UTC in winter, 07:00 UTC in summer). A local time that does not exist
  (spring-forward gap) is moved forward by the gap; an ambiguous one (fall-back) uses the
  first occurrence.
- Optional experiment: rotate categories between slots day by day.
- Missed slots are never published automatically after an outage: they are reported and
  the owner reschedules them.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .config import Settings

CATS = ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]


def local_to_utc(day: date, hhmm: str, tz: str) -> datetime:
    """Wall-clock time in ``tz`` → UTC, handling DST gaps (shift forward) and folds
    (first occurrence)."""
    z = ZoneInfo(tz)
    h, m = (int(x) for x in hhmm.split(":"))
    naive = datetime.combine(day, time(h, m))
    aware = naive.replace(tzinfo=z, fold=0)
    # a non-existent local time does not survive a round trip through UTC
    back = aware.astimezone(UTC).astimezone(z).replace(tzinfo=None)
    if back != naive:
        gap = aware.replace(fold=1).utcoffset() - aware.replace(fold=0).utcoffset()  # type: ignore[operator]
        aware = (naive + abs(gap)).replace(tzinfo=z)
    return aware.astimezone(UTC)


def slots(s: Settings, day: date) -> list[dict]:
    """The day's ten publication times (long first, then its Short), in UTC and local."""
    tz = s.fivew.timezone
    order = CATS[:]
    if s.studio.rotate_slots:
        k = day.toordinal() % len(CATS)
        order = CATS[k:] + CATS[:k]
    times = [s.fivew.schedule[c] for c in CATS]  # slot times stay in WHO..WHY order
    out = []
    for slot_time, cat in zip(times, order, strict=True):
        long_utc = local_to_utc(day, slot_time, tz)
        short_utc = long_utc + timedelta(minutes=s.studio.short_after_long_minutes)
        for fmt, when in (("long", long_utc), ("short", short_utc)):
            out.append({"date": day.isoformat(), "category": cat, "format": fmt,
                        "utc": when.isoformat(timespec="minutes"),
                        "local": when.astimezone(ZoneInfo(tz)).isoformat(timespec="minutes")})
    return sorted(out, key=lambda x: x["utc"])


def today_local(s: Settings, now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(ZoneInfo(s.fivew.timezone)).date()


def slot_for(s: Settings, day: date, category: str, fmt: str) -> str:
    return next(x["utc"] for x in slots(s, day) if x["category"] == category and
                x["format"] == fmt)


def production_dates(s: Settings, now: datetime | None = None,
                     days_that_fit: int | None = None) -> list[date]:
    """Dates the scheduler prepares now: today (or the configured start) and the reserve
    days after it, never earlier dates, and no more days than the disk can hold."""
    start = today_local(s, now)
    if s.studio.production_start:
        start = max(start, date.fromisoformat(s.studio.production_start))
    n = max(1, s.studio.reserve_days)
    if days_that_fit is not None:
        n = max(0, min(n, days_that_fit))
    return [start + timedelta(days=i) for i in range(n)]
