# 5WKnow Studio — architecture

Single-user, local-first. One Python package (`backend/src/faceless_studio`) holds all
business logic; the FastAPI app (`api.py` + `studio_api.py`) and the Typer CLI
(`cli.py` + `cli_studio.py`) are thin front doors to the same functions. The Angular
dashboard (`frontend/`) only calls the API. Remotion (`video/`) and FFmpeg render.

```
topics.json ──import──▶ SQLite (data/db/faceless.sqlite3)
                          │ topics, topic_jobs(+history), jobs, stage_runs, approvals,
                          │ tasks, task_log, control, publications, analytics_snapshots,
                          │ revenue_records, events
                          ▼
 scheduler_tick ─▶ durable queue (taskqueue.py) ─▶ QueueWorker ─▶ handlers (automation.py)
                                                                   │
            ┌──────────────────────────────────────────────────────┘
            ▼
 Pipeline (pipeline.py): research → draft (Ollama) → evidence → voice (Kokoro)
   → assets/scene plan → subtitles (faster-whisper) → render (Remotion/FFmpeg)
   → thumbnails → final approval → export → QA manifest (qa.py) → publications
```

## Key modules

| Module | Role |
|---|---|
| `pipeline.py` | Stages, content-hash freshness, derived job state, review gates, topic pairs, evidence state |
| `evidence.py` + `quantities.py` | Passage-level claim check: quantities with sign/scale/percent/currency/unit/approximation, names, negation, causation, contradictions |
| `topics.py` | Plan import, shared question validation, duplicates, revisions (old pairs archived) |
| `taskqueue.py` | Durable queue: allowlisted types, leases, heartbeats, retries/backoff, dead letter, controls |
| `automation.py` | Modes (manual/approval/autopilot), daily orchestration, autopilot rules, scheduler tick, reserve |
| `schedule.py` | Europe/Rome slots, DST handling, production dates (never backfilled) |
| `qa.py` | QA manifest (hard / warn / review; pass / fail / not_run) |
| `storage.py` | Disk guard, forecast, safe cleanup, backup/restore |
| `publishing.py` | Publication queue: dry run, manual, live (gated); idempotency; unknown outcomes |
| `analytics.py`, `reports.py` | Snapshots, revenue, weekly report |
| `export.py` | Upload package: publishable texts, checklist, URL sanitising, canonical master link |
| `thumbnails.py` | Thumbnail studio (staging + versioned swap) |

## State and integrity

- Job state is derived from artifacts + approvals (hashes); editing anything upstream
  invalidates downstream approvals automatically.
- Evidence results store the hash of the script + research they checked (`inputs_hash`);
  a stale result never counts. A topic is `verified` only when both videos' current
  results are verified.
- Pair creation holds a per-topic `flock` and writes the `topic_jobs` row last; a failed
  step removes the half-made job; `reconcile_pairs` removes crash leftovers without work.
- Queue claiming uses `BEGIN IMMEDIATE`; one running task per job/topic.
- Exports link to the canonical `render/final.mp4` (relative symlink) instead of copying.
- Thumbnails are generated in a staging folder and swapped in only when a candidate
  passes QA; previous sets are kept (`thumbnail_versions/`).
- Schema migrations are additive (`CREATE TABLE IF NOT EXISTS`), version 4.

## Background work in the server

`create_app(background=True)` (the real server) runs restart recovery (expired leases,
uploads with unknown outcome), one queue worker thread and a scheduler thread that acts
only when the owner switched the scheduler on. Tests call `create_app()` without threads.
