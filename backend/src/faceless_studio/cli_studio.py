"""5WKnow Studio commands (master prompt V2 §20, §34): daily production, durable queue,
worker, schedule, storage/backup, QA, evidence acceptance, publishing, analytics, reports.
Same functions as the API (automation, publishing, analytics …)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from .cli import JobArg, _job, _pipeline, app, console, handle_errors

queue_app = typer.Typer(help="Durable task queue (survives restarts)", no_args_is_help=True)
schedule_app = typer.Typer(help="Publishing slots (Europe/Rome) and the reserve",
                           no_args_is_help=True)
storage_app = typer.Typer(help="Disk guard, forecast, cleanup, backup", no_args_is_help=True)
publish_app = typer.Typer(help="Publication queue (dry run by default)", no_args_is_help=True)
analytics_app = typer.Typer(help="Analytics snapshots and revenue (manual import)",
                            no_args_is_help=True)
app.add_typer(queue_app, name="queue")
app.add_typer(schedule_app, name="schedule")
app.add_typer(storage_app, name="storage")
app.add_typer(publish_app, name="publish")
app.add_typer(analytics_app, name="analytics")


def _q(pl):
    from .automation import make_queue
    return make_queue(pl)


def _show(obj) -> None:
    console.print_json(json.dumps(obj, default=str))


# ----------------------------------------------------------------- daily
@app.command("daily")
@handle_errors
def daily_cmd(
    day: Annotated[str | None, typer.Option("--date", help="YYYY-MM-DD (default: today, "
                                            "Europe/Rome)")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="show, queue nothing")] = False,
    resume: Annotated[bool, typer.Option("--resume", help="also run queued work now")] = False,
    backfill: Annotated[bool, typer.Option("--backfill", help="allow a past date")] = False,
) -> None:
    """Queue the five topics of a date (idempotent). --resume then works the queue."""
    from .automation import enqueue_day, make_worker
    from .schedule import today_local
    pl = _pipeline()
    d = day or today_local(pl.s).isoformat()
    q = _q(pl)
    r = enqueue_day(pl, q, d, allow_past=backfill, dry_run=dry_run)
    for t in r["topics"]:
        console.print(f"{t['category']:5} {t['action']:36} {t['question']}")
    console.print(f"queued: {len(r['queued'])}{' (dry run)' if dry_run else ''}; disk fits "
                  f"{r['storage']['pairs_that_fit']} topic pair(s)")
    if resume and not dry_run:
        q.recover()
        w = make_worker(pl, q)
        while (t := w.run_once()) is not None:
            console.print(f"  {t['type']} {t['params']} → {t['status']}"
                          + (f" ({t['error']})" if t.get("error") else ""))


@app.command("worker")
@handle_errors
def worker_cmd(once: Annotated[bool, typer.Option("--once")] = False) -> None:
    """Run the durable queue worker (Ctrl+C stops it; work resumes after a restart)."""
    from .automation import make_worker
    pl = _pipeline()
    w = make_worker(pl)
    if once:
        w.q.recover()
        _show(w.run_once())
        return
    console.print(f"worker {w.name} running (Ctrl+C to stop)")
    try:
        w.loop()
    except KeyboardInterrupt:
        console.print("stopped; running tasks are recovered at the next start")


# ----------------------------------------------------------------- queue
@queue_app.command("status")
@handle_errors
def queue_status(status: Annotated[str | None, typer.Option()] = None,
                 limit: int = 30) -> None:
    pl = _pipeline()
    q = _q(pl)
    console.print(f"counts: {q.counts()}  paused={q.paused}  emergency_stop={q.stopped}")
    for t in q.list(status, limit):
        console.print(f"{t['id']} {t['status']:9} {t['type']:15} {json.dumps(t['params'])} "
                      f"{t['attempts']}/{t['max_attempts']} {t.get('error') or ''}"[:160])


@queue_app.command("pause")
@handle_errors
def queue_pause() -> None:
    _q(_pipeline()).set_control("queue_paused", "1", "cli")
    console.print("queue paused (running tasks finish)")


@queue_app.command("resume")
@handle_errors
def queue_resume() -> None:
    _q(_pipeline()).set_control("queue_paused", "0", "cli")
    console.print("queue resumed")


@queue_app.command("retry")
@handle_errors
def queue_retry(task_id: str) -> None:
    _show(_q(_pipeline()).retry(task_id))


@queue_app.command("cancel")
@handle_errors
def queue_cancel(task_id: str) -> None:
    _show(_q(_pipeline()).cancel(task_id))


@queue_app.command("stop")
@handle_errors
def emergency_stop(off: Annotated[bool, typer.Option("--off")] = False,
                   reason: str = "") -> None:
    """Global emergency stop (no claiming, scheduling or publishing). --off clears it."""
    _q(_pipeline()).set_control("emergency_stop", "0" if off else "1", reason or "cli")
    console.print("emergency stop cleared" if off else "[red]EMERGENCY STOP ON[/]")


@queue_app.command("mode")
@handle_errors
def set_mode_cmd(mode: str) -> None:
    """manual | approval | autopilot"""
    from .automation import set_mode
    set_mode(_q(_pipeline()), mode, "cli")
    console.print(f"mode: {mode}")


# -------------------------------------------------------------- schedule
@schedule_app.command("status")
@handle_errors
def schedule_status() -> None:
    from .automation import reserve_status
    from .publishing import missed
    pl = _pipeline()
    r = reserve_status(pl)
    console.print(f"reserve: {r['ready']}/{r['target']} masters; disk fits "
                  f"{r['disk']['days_that_fit']} day(s)")
    for m in missed(pl):
        console.print(f"[yellow]missed[/] {m['id']} {m['platform']} {m['scheduled_utc']}")


@schedule_app.command("dry-run")
@handle_errors
def schedule_dry_run(day: Annotated[str | None, typer.Option("--date")] = None) -> None:
    """The ten publication times of a day (local and UTC; DST-aware)."""
    from .schedule import production_dates, slots, today_local
    from .storage import forecast
    pl = _pipeline()
    d = date.fromisoformat(day) if day else today_local(pl.s)
    for s in slots(pl.s, d):
        console.print(f"{s['local']}  ({s['utc']} UTC)  {s['category']:5} {s['format']}")
    dates = production_dates(pl.s, days_that_fit=forecast(pl.s)["days_that_fit"])
    console.print(f"scheduler would prepare: {[x.isoformat() for x in dates] or 'nothing (disk)'}")


# --------------------------------------------------------------- storage
@storage_app.command("status")
@handle_errors
def storage_status() -> None:
    from .storage import disk, forecast
    pl = _pipeline()
    _show({"disk": disk(pl.s), "forecast": forecast(pl.s)})


@storage_app.command("cleanup")
@handle_errors
def storage_cleanup(apply: Annotated[bool, typer.Option("--apply")] = False) -> None:
    """Regenerable temporary files only (dry run unless --apply)."""
    from .storage import cleanup
    pl = _pipeline()
    q = _q(pl)
    r = cleanup(pl.s, {t["job_id"] for t in q.list("running") if t["job_id"]}, apply,
                {j["id"] for j in pl.studio.list_jobs("EXPORTED")})
    for it in r["items"]:
        console.print(f"{it['bytes'] / 1e6:8.1f} MB  {it['reason']:32} {it['path']}")
    console.print(f"{'removed' if apply else 'would remove'} {r['bytes'] / 1e6:.1f} MB")


@app.command("backup")
@handle_errors
def backup_cmd() -> None:
    """Database (consistent online copy), settings and topic plan → data/backups/."""
    from .storage import backup
    _show(backup(_pipeline().s))


@app.command("restore")
@handle_errors
def restore_cmd(folder: Path) -> None:
    """Put a backup's database back (stop the app first)."""
    from .storage import restore
    _show(restore(_pipeline().s, folder))


# -------------------------------------------------------- QA and evidence
@app.command("qa")
@handle_errors
def qa_cmd(job_id: JobArg, quick: Annotated[bool, typer.Option("--quick")] = False) -> None:
    """QA manifest (hard failures, warnings, human-review items) → <job>/qa.json."""
    from .qa import build
    pl = _pipeline()
    jid = _job(pl, job_id)
    r = build(pl, jid, deep=not quick)
    for c in r["checks"]:
        if c["status"] != "pass":
            console.print(f"{c['level']:6} {c['status']:7} {c['group']:10} {c['name']}: "
                          f"{c['detail']}"[:180])
    colour = {"pass": "green", "needs_review": "yellow", "blocked": "red"}[r["overall"]]
    console.print(f"[{colour}]{r['overall']}[/]: {r['hard_failures']} hard, "
                  f"{r['review_items']} review, {r['warnings']} warnings")


@app.command("find-figure-sources")
@handle_errors
def find_figure_sources_cmd(job_id: JobArg) -> None:
    """Figure claims with one source: add the sources Wikipedia cites for those figures,
    then check the evidence again (network; robots.txt respected)."""
    pl = _pipeline()
    r = pl.strengthen_evidence(_job(pl, job_id))
    for line in r["log"]:
        console.print(f"  {line}")
    console.print(f"evidence: {r['status']}")


@app.command("accept-evidence")
@handle_errors
def accept_evidence_cmd(job_id: JobArg, reason: str) -> None:
    """You fact-checked the open evidence problems yourself: accept them for exactly this
    script + research (any later change invalidates it)."""
    pl = _pipeline()
    _show(pl.accept_evidence(_job(pl, job_id), reason))


# ------------------------------------------------------------ publishing
@publish_app.command("plan")
@handle_errors
def publish_plan(job_id: JobArg) -> None:
    from .publishing import plan
    pl = _pipeline()
    for r in plan(pl, _job(pl, job_id)):
        console.print(f"{r['id']} {r['platform']:8} {r['mode']:8} {r['status']:10} "
                      f"{r['scheduled_utc']}")


@publish_app.command("list")
@handle_errors
def publish_list(status: Annotated[str | None, typer.Option()] = None) -> None:
    from .publishing import list_all
    for r in list_all(_pipeline().studio.db, status):
        console.print(f"{r['id']} {r['job_id']} {r['platform']:8} {r['mode']:8} "
                      f"{r['status']:11} {r['scheduled_utc']} {r['url'] or r['error'] or ''}")


@publish_app.command("run")
@handle_errors
def publish_run(pub_id: str) -> None:
    """Process one publication now (dry run validates; manual marks it ready)."""
    from .publishing import run
    pl = _pipeline()
    _show(run(pl, pub_id, _q(pl)))


@publish_app.command("record")
@handle_errors
def publish_record(pub_id: str, url: str, remote_id: str = "") -> None:
    """You posted it yourself: store the post's URL."""
    from .publishing import record_manual
    _show(record_manual(_pipeline(), pub_id, url, remote_id))


# ------------------------------------------------------------- analytics
@analytics_app.command("import")
@handle_errors
def analytics_import(file: Path) -> None:
    """CSV or JSON observations (see docs/USER_GUIDE.md for the columns)."""
    from .analytics import import_rows, parse_file
    pl = _pipeline()
    rows = parse_file(file.name, file.read_bytes())
    _show(import_rows(pl.studio.db, rows, "manual-json" if file.suffix == ".json"
                      else "manual-csv"))


@analytics_app.command("report")
@handle_errors
def analytics_report() -> None:
    """Weekly optimization report (Markdown + JSON in data/reports/)."""
    from .reports import weekly
    r = weekly(_pipeline())
    console.print("\n".join(r["files"]))


@analytics_app.command("revenue")
@handle_errors
def analytics_revenue(kind: str, source: str, period_start: str, period_end: str,
                      amount: float, currency: str, note: str = "") -> None:
    """Record actual revenue (or a clearly labelled forecast)."""
    from .analytics import add_revenue
    _show(add_revenue(_pipeline().studio.db, kind, source, period_start, period_end, amount,
                      currency, note))
