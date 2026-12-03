# Test results

Actual commands and results, newest first. Mocked integrations are marked as such; no real
upload has ever been performed.

## 2026-12-03 — web search, reading numbers, speed

| Command | Result |
|---|---|
| full backend suite | **373 passed, 1 deselected, 0 failed** (5 min 51 s) |
| `ruff check src tests`; `npx ng build`; `npx ng test --watch=false` | clean; OK; 16 passed |
| Live (scratch), GPU: research of 2 topics | 8 s and 28 s (incl. search spacing); 5-6 sources |
| Live, GPU: scripts | Short 17-46 s, long 72-91 s |
| Live, GPU: whole topic (before grouping the AI work) | Short 279 s, Short + long 762 s |
| Live, processor only (GPU lost): whole topic | Short 636 s, Short + long 1,469 s |
| Render benchmark, one Short (2,507 frames) | 66 s → 42 s |

## 2026-12-03 — one click, series style, titles, sounds

| Command | Result |
|---|---|
| full backend suite | **343 passed, 1 deselected, 0 failed** (5 min 53 s); then 1 test added, passed |
| `ruff check src tests`; `npx ng build`; `npx ng test --watch=false` | clean; OK; 16 passed |
| Live (scratch) one click, 4 Dec topics | WHY Short 528 s, WHO Short 279 s after 37 s research (script, voice, pictures, render, thumbnails); both ready to confirm |
| Live (scratch) WHY long video remade in new style | 433 s, 406 s long, ready to confirm |
| Live (scratch) Confirm as "claude-test" | approved, export package made, nothing uploaded |
| Old videos (copy of the real data) | voice and render still current for all 24 |

## 2026-12-03 — subject photos, WHEN research, hooks, 27 scene types

| Command | Result |
|---|---|
| full backend suite (after the last backend change) | **323 passed, 1 deselected, 0 failed** (4 min 42 s) |
| `ruff check src tests`; `npx ng build`; `npx ng test --watch=false` | clean; OK; 15 passed |
| Live (scratch) research + script, 2 Dec WHEN Short | 4 sources, 179 words, 449 s |
| Live (scratch) rainforest pair, Remotion | Short 84 s, 3 photos; long 431 s, 11 photos of 34 scenes; frames reviewed (caption/logo overlap fixed after, checked on one still) |

## 2026-12-02 — object drawings redrawn

| Command | Result |
|---|---|
| full backend suite (also covers Shorts photos and the zoom fix) | **310 passed, 1 deselected, 0 failed** (5 min 01 s) |
| `ruff check src tests` | clean |
| Remotion stills: 13 objects 16:9, telescope 9:16, globe/gears at 3 frames, 2 thumbnails | all rendered; reviewed visually |

## 2026-12-02 — real photos, caption overlap

| Command | Result |
|---|---|
| full backend suite | **308 passed, 1 deselected, 0 failed** (6 min 10 s) |
| `ruff check src tests`; `npx ng build`; `npx ng test --watch=false` | clean; OK; 15 passed |
| Live photo search + preview render, scratch copy of the mall long video | 3 photos, 246 s, validation ok; frames reviewed |

## 2026-12-02 — second sources for figures

| Command | Result |
|---|---|
| full backend suite | **298 passed, 1 deselected, 0 failed** (4 min 47 s) |
| `ruff check src tests` | All checks passed |
| frontend build + tests | build OK, 14 passed |
| Live `strengthen_evidence` on the atmosphere job (scratch data) | cited SFSU page robots-disallowed; Springer chapter DOI title only → still insufficient |
| Live `figure_sources` for "384,399 km" (Moon) | Wieczorek 2006 DOI found via shortened footnote; no abstract → not confirmed (now not added) |

## 2026-12-02 — figures for quantity questions

| Command | Result |
|---|---|
| full backend suite | **293 passed, 1 deselected, 0 failed** (4 min 39 s) |
| `ruff check src tests` | All checks passed |
| Live (scratch data, qwen3:4b) "What is the Earth's atmosphere made of?" | research → excerpt opens with "dry air contains 78.08% nitrogen, 20.95% oxygen…"; the script states those figures; evidence: single_source (Wikipedia only) after fixing a false "contradiction" from NASA's fact-sheet table; 0 charts (correct) |

## 2026-12-01 — visual data layer

| Command | Result |
|---|---|
| full backend suite | **289 passed, 1 deselected, 0 failed**, exit 0 (4 min 52 s) |
| `ruff check src tests` | All checks passed |
| Remotion stills of the 9 data scene types, 9:16 + 16:9 (scratch data) | 18 rendered, 0 failed; reviewed visually, 3 issues fixed and re-rendered |
| Live (scratch data, Ollama qwen3:4b): "largest planets" | research 161 s; the model refused: research lacked size figures (gate working) |
| Live: "What is the Earth's atmosphere made of?" | research 321 s, draft 148 s, evidence 6 s → insufficient (single-source claims), 0 data scenes (correct fail-closed) |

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
