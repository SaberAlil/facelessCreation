"""Weekly optimization report (master prompt V2 §27, §33): Markdown + JSON in
data/reports/. Built only from data actually collected (stage runs, tasks, publications,
analytics snapshots, revenue records). Observations and recommendations are separate, and
a recommendation is only made when the sample is large enough."""

from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta
from typing import Any

from . import analytics
from .util import atomic_write_text, utcnow, write_json

MIN_SAMPLE = 10  # videos with data before comparing categories/slots


def weekly(pl: Any, week_end: date | None = None) -> dict[str, Any]:
    db = pl.studio.db
    end = week_end or date.today()
    start = end - timedelta(days=6)
    lo, hi = start.isoformat(), (end + timedelta(days=1)).isoformat()
    runs = db.all("SELECT stage, status, duration_s, peak_rss_mib, peak_vram_used_mib, error "
                  "FROM stage_runs WHERE started >= ? AND started < ?", (lo, hi))
    exports = [r for r in runs if r["stage"] == "export" and r["status"] == "ok"]
    renders = [r for r in runs if r["stage"] == "render" and r["status"] == "ok"]
    failed_runs = [r for r in runs if r["status"] == "failed"]
    causes = Counter((r["error"] or "unknown").split(":")[0] for r in failed_runs)
    tasks = db.all("SELECT type, status, error_class FROM tasks WHERE created >= ? AND "
                   "created < ?", (lo, hi))
    pubs = db.all("SELECT platform, status FROM publications WHERE updated >= ? AND "
                  "updated < ?", (lo, hi))
    snaps = analytics.summary(db)
    rev = analytics.revenue_summary(db)
    by_stage: dict[str, list[float]] = {}
    for r in runs:
        if r["status"] == "ok" and r["duration_s"]:
            by_stage.setdefault(r["stage"], []).append(r["duration_s"])
    observations = {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "production": {"renders": len(renders), "exports": len(exports),
                       "failed_stage_runs": len(failed_runs),
                       "main_failure_causes": causes.most_common(5)},
        "tasks": dict(Counter(t["status"] for t in tasks)),
        "publications": dict(Counter(f"{p['platform']}:{p['status']}" for p in pubs)),
        "analytics": snaps,
        "revenue_actual": rev["actual_by_currency"],
        "resources": {k: {"runs": len(v), "avg_s": round(sum(v) / len(v), 1),
                          "max_s": round(max(v), 1)} for k, v in by_stage.items()},
        "peak_ram_mib": max((r["peak_rss_mib"] or 0 for r in runs), default=None),
        "peak_vram_mib": max((r["peak_vram_used_mib"] or 0 for r in runs), default=None),
    }
    recs: list[dict[str, str]] = []
    vids = sum(v["videos_with_data"] for v in snaps.values())
    if vids < MIN_SAMPLE:
        recs.append({"recommendation": "Keep the current mix and collect more data",
                     "evidence": f"analytics for {vids} video(s); at least {MIN_SAMPLE} are "
                                 "needed before changing strategy"})
    if failed_runs:
        cause, n = causes.most_common(1)[0]
        recs.append({"recommendation": f"Fix the most frequent failure: {cause}",
                     "evidence": f"{n} failed stage run(s) this week"})
    if observations["production"]["exports"] < 10 * 7 and runs:
        recs.append({"recommendation": "Production is below the 10 masters/day target: check "
                                       "the benchmark before adding volume",
                     "evidence": f"{len(exports)} exports in 7 days"})
    nxt = db.all("SELECT date, category, question FROM topics WHERE date > ? AND date <= ? "
                 "ORDER BY date", (end.isoformat(), (end + timedelta(days=7)).isoformat()))
    report = {"created": utcnow(), "observations": observations, "recommendations": recs,
              "next_week_questions": nxt}
    out = pl.s.data_dir / "reports" / f"weekly-{end.isoformat()}"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_json(out.with_suffix(".json"), report)
    atomic_write_text(out.with_suffix(".md"), to_markdown(report))
    return {**report, "files": [str(out.with_suffix(".json")), str(out.with_suffix(".md"))]}


def to_markdown(r: dict[str, Any]) -> str:
    o = r["observations"]
    p = o["production"]
    lines = [f"# 5WKnow weekly report {o['period']['start']} → {o['period']['end']}", "",
             "## Observations (collected data only)", "",
             f"- Renders: {p['renders']}, exports: {p['exports']}, failed stage runs: "
             f"{p['failed_stage_runs']}",
             f"- Main failure causes: {p['main_failure_causes'] or 'none'}",
             f"- Tasks: {o['tasks'] or 'none'}",
             f"- Publications: {o['publications'] or 'none'}",
             f"- Peak RAM: {o['peak_ram_mib']} MiB, peak VRAM: {o['peak_vram_mib']} MiB", ""]
    for plat, s in o["analytics"].items():
        lines.append(f"- {plat}: {s['videos_with_data']} video(s) with analytics; totals of "
                     f"latest lifetime snapshots: {json.dumps(s['totals_latest_lifetime'])}")
    lines.append(f"- Actual revenue: {o['revenue_actual'] or 'none recorded'}")
    lines += ["", "## Stage times", ""]
    for k, v in o["resources"].items():
        lines.append(f"- {k}: {v['runs']} runs, avg {v['avg_s']} s, max {v['max_s']} s")
    lines += ["", "## Recommendations (with their evidence)", ""]
    for rec in r["recommendations"]:
        lines.append(f"- {rec['recommendation']} — {rec['evidence']}")
    lines += ["", "## Next week's planned questions", ""]
    for q in r["next_week_questions"][:35]:
        lines.append(f"- {q['date']} {q['category']}: {q['question']}")
    return "\n".join(lines) + "\n"
