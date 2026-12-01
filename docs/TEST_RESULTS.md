# Test results

Actual commands and results, newest first. Mocked integrations are marked as such; no real
upload has ever been performed.

## 2026-12-01 — V2 implementation session (branch `5wknow-studio`)

| Command | Result |
|---|---|
| `cd backend && ~/.venvs/app/bin/python -m pytest -q -p no:cacheprovider` (baseline, before changes) | 210 passed, 1 deselected, exit 0 (4 min 36 s) |
| same, mid-session run 1 | 266 passed, 1 failed (`config/default.yaml` lacked the new `studio` section → regenerated) |
| same, mid-session run 2 | 1 failure: `test_crash_recovery` flaky (≈ 1 in 2) → root cause: lease timestamps had whole-second precision, delaying recovery by up to 1 s; fixed (milliseconds), then 8/8 standalone runs passed |
| same, final run (all fixes included) | **273 passed, 1 deselected, 0 failed**, exit 0 (4 min 28 s) |
| `~/.venvs/app/bin/ruff check src tests` | All checks passed |
| `cd frontend && npx ng build` | bundle generated (430 kB initial) |
| `cd frontend && npx ng test --watch=false` | 14 passed (2 files) |
| `uvicorn faceless_studio.api:app` on a scratch data folder (smoke) | worker + scheduler threads start, `/api/studio/overview` 200 with GPU info, emergency stop persists, POST without `X-Faceless` → 403, no errors in the log |
| `faceless daily --date 2026-12-02 --dry-run` (real database; queued nothing, but opening it applied the additive schema-4 migration: new empty tables only) | 5 topics, "disk fits 17 topic pair(s)" |
| `faceless schedule dry-run --date 2027-03-28` (DST day) | 09:00 local = 07:00 UTC; long first, Short +45 min |
| QA manifest on a real exported Short (no file written) | 4.2 s with FFmpeg scans; correctly blocked: stale evidence (old file without hash), old-format package |

New test files: `test_evidence_v2.py`, `test_export_urls.py`, `test_phase1.py`,
`test_automation.py`, `test_studio_api.py`, `test_crash_recovery.py` (real SIGKILL of a
worker process), `test_qa_samples.py` (deliberately broken videos), `studio.spec.ts`.

Mocked (not real operation): publishing live path (upload function replaced by a failing
stub to test unknown outcomes), frontend specs (HTTP mocked), resource limits in the
daily/scheduler tests (disk thresholds lowered because this disk is nearly full).

Not run this session: an end-to-end production of a topic (Acceptance A), five-topic day,
reserve, benchmark (disk: 5.9 GB free).
