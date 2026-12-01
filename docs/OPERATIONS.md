# Operations

All commands run inside the dev container from the repository root
(`~/.venvs/app/bin/faceless` is on the PATH as `faceless`).

## Start / stop

```bash
# backend (API + durable worker + scheduler thread; scheduler acts only when switched on)
cd backend && ~/.venvs/app/bin/uvicorn faceless_studio.api:app --host 127.0.0.1 --port 8000
# dashboard
cd frontend && npx ng serve        # http://localhost:4200
```
Stop with Ctrl+C. Running tasks are recovered at the next start (expired lease → queued
again; an upload in progress → `needs_check`). Nothing publishes after a restart unless
live publishing was authorized and a publication is run.

Without the server, the CLI does the same work:

```bash
faceless daily --date 2026-12-02 --dry-run   # what would be produced
faceless daily --date 2026-12-02             # queue the five topics (idempotent)
faceless worker                              # work the queue (Ctrl+C to stop)
faceless queue status | pause | resume | retry ID | cancel ID | stop [--off] | mode approval
faceless schedule status | dry-run --date 2027-03-28
faceless qa JOB [--quick]                    # QA manifest → <job>/qa.json
faceless accept-evidence JOB "what you checked"
faceless publish plan JOB | list | run PUB | record PUB URL
faceless analytics import file.csv | report | revenue actual youtube 2027-01-01 2027-01-31 12.5 EUR
faceless storage status | cleanup [--apply]
faceless backup ; faceless restore data/backups/backup-…
faceless doctor                              # dependencies, GPU, models
```

## Modes

- **approval** (default): topics are prepared up to each review; you approve in the app.
- **manual**: nothing is scheduled.
- **autopilot**: passes a review gate only when every mandatory check passes with no
  human-review item. Today the semantic fact check is always a human item, so autopilot
  still stops at the final approval.

## Storage

Measured on this machine (2026-12-01): a Short job ≈ 45 MB, a long job ≈ 180 MB (before the
export de-duplication). The guard keeps `studio.min_free_gb` (2 GB) free and refuses work
that would cross it. `faceless storage status` shows the forecast.

## Backups

`faceless backup` (or System page) → `data/backups/backup-<time>/` with a consistent copy of
the database, the settings and the topic plan, integrity-checked. Restore: stop the app,
`faceless restore <folder>` (the current DB is kept as `*.before-restore`). Media files
are not in backups.

## Updating

`git pull` on the host, then in the container: `cd backend && ~/.venvs/app/bin/pip install -e .[ai,api,dev]`,
`cd frontend && npm ci`, `cd video && npm ci`. The database migrates itself (additive).
