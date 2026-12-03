# 5WKnow Studio — implementation checklist (authoritative)

Spec: `5wknow-master/5wknow-master/MASTER_IMPLEMENTATION_V2.md` (extends
`5wknow-master/MASTER_PROMPT.md`). Status values: **Tested** (automated tests and/or a
recorded run) · **Implemented, untested** · **Partial** · **Blocked** · **Not started**.
Never "Tested" because a file or button exists. Last update: 2026-12-01.

## Phase 0 — audit and branches
| Requirement | Status | Evidence / notes |
|---|---|---|
| Inspect branches, compare `faceless-studio` with `5wknow-studio-upgrade` | Tested | Upgrade branch = 1 commit `daf017b` (11 files). Reviewed; not merged (see below) |
| Review ChatGPT checkpoint, run its tests | Tested | Its `source_url` had `def _credits(` pasted into the safe-character string, so "(" was never encoded and its own Gruen test would fail. Ideas re-implemented with tests instead of merging |
| Dedicated dev branch | Tested | Local branch `5wknow-studio` (not pushed; the owner commits) |
| Baseline tests | Tested | 210 passed, 1 deselected (before changes) |
| Hardware re-measured | Tested | 20 threads, 15 GiB RAM, RTX 4050 6 GiB, **5.9 GB free of 444 GB (99 % full)** |

## Phase 1 — critical correctness (§9)
| Requirement | Status | Evidence |
|---|---|---|
| 9.1 Numbers: 3.14≠314, sign, %, million/billion, currency, units, dates, approx/bounds | Tested | `quantities.py`; `test_evidence_v2.py` (14 parametrised cases) |
| 9.1 Passage-level support (not whole-document overlap) | Tested | `evidence.assess`; scattered-words test |
| 9.1 Negation contradictions, causation vs correlation, different subjects | Tested | `test_evidence_v2.py` |
| 9.1 Contradicting source blocks a claim ("conflicting") | Tested | even with two supporters |
| 9.1 Material claims without numbers need evidence; uncovered names/numbers block | Tested | |
| 9.1 Semantic entailment | **Partial** | Lexical/structured only; recorded as such; a human-review item in QA and autopilot (fail closed) |
| 9.2 Independent short/long evidence; topic verified only if both current & verified | Tested | `topic_evidence_status`; `test_phase1.py` |
| 9.2 Evidence invalidated when script/research change | Tested | `inputs_hash`; "stale" state |
| 9.2 Owner acceptance tied to exact script+research | Tested | approvals kind `evidence` |
| 9.3 Concurrency-safe idempotent pair creation, no orphans | Tested | flock + row-last + cleanup; 6-thread test; `reconcile_pairs` |
| 9.4 Same validation for imported/edited/replacement questions | Tested | `validate_question` (length, "?", starts with its W word) |
| 9.4 Question change invalidates old work (new versioned pair, old kept) | Tested | `topic_jobs_history` |
| 9.4 Near-duplicate detection incl. produced videos | Tested | content-word Jaccard ≥ 0.75 |
| 9.5 Plain URLs, `(`→`%28`, no double encoding, Markdown removed, unsafe schemes refused | Tested | `test_export_urls.py` |
| 9.5 Title/URL on separate lines, never cut mid-entry, 5000-byte limit | Tested | |
| 9.5 Publishable text separated from operator instructions | Tested | `youtube-title.txt`, `UPLOAD-CHECKLIST.txt`; integration test |
| 9.6 Canonical master, no duplicate MP4 in export | Tested | relative symlink; tamper test still invalidates |
| 9.7 Thumbnails: previous valid set kept until a new one passes; versions kept | Tested | staging + `thumbnail_versions/` |
| 9.8 Durable task execution | Tested | Phase 5 |
| 9.9 Visual/content QA | Tested (partial coverage) | Phase 6 |
| Storage guard (min free, per-render reservation) | Tested | `storage.require_space` in produce/render |

## Phase 2 — research and editorial intelligence (§10, §11)
| Requirement | Status | Notes |
|---|---|---|
| Origin questions read the Etymology/History section | Tested | earlier session (Black Friday) |
| Fact bank: supporting passage per claim/source | Partial | stored in evidence.json (`passages`); no separate verified-facts table, no units/geo/temporal fields yet |
| Topic scoring (curiosity/demand/performance/visual/originality/reliability) | Partial (tested) | `scoring.py`, `GET /api/topics/{id}/score`, Topics page. Curiosity/visual are labelled heuristics; search demand "unavailable" (no authorised source); channel performance needs ≥ 10 videos with analytics; reliability gate from evidence |
| Search-demand evidence, trends | Not started | no free authorised source chosen yet |
| Replacement topic on failed verification | Not started | today: topic stays "insufficient"; owner rewords via Topics page |
| Future calendar beyond 2027 | Not started | |
| Source cache expiry/refresh | Partial | cache exists; cleanup removes texts older than 30 days |

## Phase 3 — scripts and visual planning (§12, §15)
| Requirement | Status | Notes |
|---|---|---|
| 25 scene types preserved, ObjectRow + SceneryAnimation added (27) | Tested | `test_scene_library.py` |
| Evidence-backed visual data layer (numbers only from verified claims, provenance in `visual_data.json`, source note on screen) | Tested | `visual_data.py`; `test_visual_data.py` (16); assets stage uses only evidence current for the script; verified-claim set is part of the assets freshness hash |
| Planner use of BarChart, LineChart, PieChart, SizeComparison, DistanceComparison, ScientificDiagram, CrossSection, OrbitAnimation, PortraitCard | Tested (unit + Remotion render of every type, 9:16 and 16:9) | Render review fixed: duplicated "Source:", pie legend rounding 0.9 % to 1 %, portrait size-comparison overlap |
| ImageReveal | Tested | licensed photo search, named things + subject, long and Shorts (`photos.py`, `test_photos.py`); on by default for new jobs; rainforest pair: 11 of 34 scenes, 3 in the Short |
| Research excerpts for quantity questions (composition/size/distance/count/time/speed) | Tested | `research.quantity_kind`; paragraphs with comparable figures weighted (multiplying topic relevance), figure sentence moved first so the writer's 800-char window has it |
| Claims linked to scenes when the writer gives no links | Tested | a claim whose 2+ figures are all in a scene's narration |
| False contradictions in value lists (evidence) | Tested (fixed) | contradiction only one-to-one; lists → unsupported |
| Rounded figures, ppm ↔ %, thin-space thousands | Tested | claim with decimals = source rounded to its written decimals and ≤ 0.5 % apart (78.08 ← 78.084); "1.5 million" ≠ 1,520,000; "300" ≠ 317 |
| Second sources for figure claims (Wikipedia citations of the block stating the figures) | Tested (offline) / live: no confirmation yet | `evidence.cited_urls`, `figure_sources`, `Pipeline.strengthen_evidence` (both videos of a pair), `faceless find-figure-sources`, API + Quality-page button; runs automatically in topic production. Live: citations found (SFSU page, Springer chapter, Wieczorek 2006) but robots-blocked or title-only papers → claims stay insufficient (correct) |
| Data scenes in real scripts | Partial | live run 2026-12-02 (atmosphere): the writer now states "78.08% nitrogen, 20.95% oxygen, and 0.93% argon"; it would draw as a PieChart, but the claim is single-source (only Wikipedia; NASA lists argon in ppm) → no chart (correct). Distance/size questions still open with weaker paragraphs (Moon distance, largest planet) |
| ≥ 5 hook candidates per video, scored | Not started | |
| Script version history, per-scene regeneration | Partial | drafts folder keeps versions; no per-scene regeneration |

## Phase 4 — narration, captions, render, thumbnails, metadata (§13, §16-19)
| Requirement | Status | Notes |
|---|---|---|
| Strict duration gates on the final file | Tested | earlier (boundary tests) |
| Approximate caption timing never passes silently | Tested | QA review item + final checklist |
| Web search per topic, parallel production, spoken numbers | Tested | `websearch.py`, `speech.py`, `test_speed_search.py` |
| One click per video (owner confirms the finished video; facts listed; contradictions block) | Tested | `one_click.py`, `test_one_click.py`, live on a scratch copy; replaces the script/pictures approvals by owner decision of 3 Dec 2026 |
| Series voices and colours, spoken closing line, sound effects, ranked titles | Tested | job option `style: 2` |
| Thumbnails ≥ 3 horizontal + vertical, QA, history | Tested | earlier + atomic swap; hooks ≤ 4 words / 24 characters |
| ≥ 5 title candidates, rule-checked, stored for A/B | Partial (tested) | `titles.py` → `titles.json` in each export; variants from question/script/subject only (no LLM ideas yet) |
| Playlists, related-video recommendations | Not started | |
| Pronunciation dictionary, voice previews in UI | Not started | |
| Hashtags 3–5 | Tested | export uses 5 |

## Phase 5 — persistent automation (§20-22)
| Requirement | Status | Evidence |
|---|---|---|
| SQLite queue: allowlisted types, validated params, priorities, dependencies | Tested | `test_automation.py` |
| Leases, heartbeats, atomic claim, one task per job/topic | Tested | |
| Idempotency keys, retries + exponential backoff, max attempts, dead letter, error classes | Tested | |
| Cancel (queued / running-safe), pause/resume, emergency stop | Tested | |
| Restart recovery after a real process crash (SIGKILL) | Tested | `test_crash_recovery.py` (Acceptance D, queue level) |
| Daily orchestration (`faceless daily`, dry run, idempotent, no backfill) | Tested | |
| Modes manual / approval / autopilot (autopilot never bypasses checks) | Tested (rules) / Implemented, untested (end-to-end autopilot run) | |
| Europe/Rome slots, DST gap/fold, long before Short (+45 min) | Tested | |
| Reserve status limited by measured disk | Tested | 7-day reserve impossible on this disk (see blockers) |
| Scheduler thread in the server (off until the owner enables it) | Tested (smoke) | uvicorn run on scratch data |

## Phase 6 — QA (§23)
| Requirement | Status | Notes |
|---|---|---|
| QA manifest per video, hard/warn/review, not_run ≠ pass | Tested | `qa.py`; real Short scanned in 4.2 s |
| Black frames, frozen picture, long silences (FFmpeg) | Tested | `test_qa_samples.py`: deliberately broken samples (black+silent, frozen to the end, clean moving). Found and fixed: a freeze/silence lasting to the end of the file was not reported |
| Packaging checks (URLs, limits, chapters, SRT, files) | Tested (via export integration) | |
| Pixel-level caption/logo collision scan | Not started | recorded as not_run (warn) |

## Phase 7 — frontend (§30)
| Requirement | Status | Notes |
|---|---|---|
| Sidebar, brand tokens, light/dark switch, responsive | Tested (build + spec) | |
| Studio dashboard, Topics, Factory, Quality, Publishing, Insights, System | Tested (spec with mocked HTTP) + build | every control calls a real endpoint |
| Script/scene/voice/thumbnail studios as separate modules | Partial | existing job steps cover script, pictures, video, publish |
| Calendar weekly/daily views | Not started | month view exists |
| Browser end-to-end tests | Not started | |

## Phase 8 — publishing (§25)
| Requirement | Status | Notes |
|---|---|---|
| Publication queue, idempotency by artifact hash, dry run, manual recording | Tested | |
| Unknown upload outcome → needs_check, never blind retry | Tested | |
| Missed slots never auto-published; reschedule | Tested | |
| Live authorization (settings + typed phrase) and emergency stop | Tested | |
| YouTube OAuth + resumable upload | **Blocked** | needs the owner's Google OAuth client and API audit (uploads stay private otherwise) |
| TikTok Content Posting API | **Blocked** | needs an audited TikTok developer app; manual export provided |

## Phase 9 — analytics, growth, monetization (§26-29)
| Requirement | Status | Notes |
|---|---|---|
| CSV/JSON import, validation, all-or-nothing, nulls for unavailable | Tested | |
| Snapshot history, duplicates skipped, timestamps normalised | Tested | |
| Lifetime totals from latest snapshot (not summed); platforms not merged | Tested | |
| Revenue actual vs forecast, currencies separate, overlap warning | Tested | |
| Weekly report MD+JSON, sample-size guard | Tested (API) | |
| Official analytics APIs | Blocked | needs OAuth (same as publishing) |
| Growth engine analyses (hooks, titles, thumbnails, slots), series/playlists | Not started | |

## Phase 10 — docs, acceptance, benchmark
| Requirement | Status | Notes |
|---|---|---|
| Docs (ARCHITECTURE, OPERATIONS, SECURITY, PUBLISHING_SETUP, TROUBLESHOOTING, USER_GUIDE, API_REFERENCE, TEST_RESULTS) | Done | API reference generated from OpenAPI |
| Acceptance A (one fully verified topic end to end) | Not started | needs a production run with evidence passing; disk-limited |
| Acceptance B (five topics, ten masters) | Blocked | disk (≈ 2 production days fit) and benchmark not run |
| Acceptance C (three-day reserve) | Blocked | disk |
| Acceptance D (crash recovery) | Tested (queue level) | full pipeline-stage interruption not yet run |
| Acceptance E (publishing dry run) | Tested | |
| Acceptance F (frontend) | Partial | unit/spec + build; no browser E2E |
| Acceptance G (benchmark) | Not started | earlier measurements: long voice+render ≈ 8 min; ten videos/day not demonstrated |

## Blockers for the owner
1. **Disk**: 5.9 GB free (99 % used). The 7-day reserve (70 masters) needs ≈ 15 GB+; today ≈ 2 days fit.
2. **YouTube publishing/analytics**: OAuth client + Google API audit (unaudited uploads stay private).
3. **TikTok**: audited Content Posting API app; until then manual upload.
4. **Monetization data**: only manual entry until official APIs are authorised.
