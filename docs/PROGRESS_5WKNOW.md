# 5WKnow — implementation progress

Spec: `5wknow-master/MASTER_PROMPT.md`. Plan: `docs/MIGRATION_PLAN.md`. Audit: `docs/AUDIT.md`.
Update this file at every verified checkpoint so a new session can continue from here.
Mark items only as **tested**, **implemented, untested**, or **not started**.

## Checkpoint 1 — 1 Dec 2026 (Stages A + B)

Tested:
- Audit + baseline recorded (`docs/AUDIT.md`): 145 backend tests pass before changes.
- `fivew` settings section (`config.py`, `config/default.yaml`): brand, slogan, timezone,
  categories, gates, retries, reserve, schedule; validators refuse paid services/APIs/
  assets, non-zero budget, wrong categories, bad times. `publish_enabled: false`.
- Duration gates are the single source of truth (`Settings.duration_gate()`):
  Shorts 60 < d < 90 (exclusive, target 80), long 360 ≤ d ≤ 600 (inclusive, target 480).
  Used by voice fitting, video validation (a final render outside the gate fails), the
  final checklist and the API. Shorts scripts now target 160–185 words (≈80 s).
  Tests: `tests/test_fivew.py` (boundaries 59.99/60/60.01/89.99/90/359.99/360/600/600.01).
- Database schema 3: `topics` + `events`. `faceless topics import|day|status|revise`.
  Real plan imported into `data/db/faceless.sqlite3`: 1,975 topics 2026-12-02 → 2027-12-31;
  second import added 0 (idempotent); revisions keep the original question.
- Banner: slogan "Five Questions. Five Answers. Every Day." (`backend/scripts/brand_assets.py`,
  reproducible); logo, profile picture and watermark unchanged (hashes checked).
- Full backend suite after the changes: 171 passed (26 new), ruff clean.

## Checkpoint 2 — 1 Dec 2026 (Stages B2 + C, in progress)

Tested (unit/integration, offline):
- `evidence.py`: second sources from the reputable references a Wikipedia article cites
  (host allowlist, robots.txt, one per site, ≥ 500 chars, polite pause); word-overlap claim
  check (numbers + names must appear, ≥ 60 % content words) against the **full** cached
  source text (`data/cache/source_text/`); rule ≥ 2 independent sites or an owner-marked
  `PRIMARY:` source; uncovered narration numbers block; fails closed. `pipeline.evidence()`
  writes `evidence.json` and sets `topics.research_status`. CLI `faceless evidence JOB`.
- Topic research: subject article first ("History of …" for WHO/WHEN/WHERE), then a phrase
  search whose titles must name the subject; 4,000-char excerpts.
- `scene_plan.py`: schema v1 (types allowlist + strict per-type props, claim refs, ordered
  non-overlapping measured frames, chapters, disclosure, outro), deterministic planner (no
  model; all on-screen text verbatim from the script/question), measured timing, YouTube
  chapter lines (first 0:00, ≥ 3, ≥ 10 s apart).
- `make_pair(topic_id)` (`faceless topics make ID [--draft]`): linked short + long jobs
  (`topic_jobs` table, idempotent), animated visuals, shared research.
- Animated assets: one programmatic scene per narration scene + still PNG fallback (FFmpeg
  renderer / previews); Remotion `video/src/scenes.tsx`: QuestionReveal, FactCard,
  BigNumber (count-up), Timeline (draw-on), AnswerReveal, BrandOutro (last 2.5 s), brand
  tokens and category accents, responsive 9:16 / 16:9, text kept out of caption zones.
- Long storyboard: JSON schema now forces exactly one scene per paragraph (min/maxItems).
- Long export: chapters (measured) + sources list in youtube.txt.

Live run on 2026-12-02-who ("Who helped establish our understanding of black holes?"),
test data folder, test approvals marked `claude-test`:
- Research: Wikipedia *Black hole* + 1 second source (NSF). Other cited references were
  robots-disallowed, thin, or failed.
- Evidence: short 3/14 claims verified (11 single-source), long 6/25 → **insufficient**
  (correct: the gate blocks; owner review or more sources needed).
- Render results (Remotion, measured with ffprobe):
  - Long: **412.5 s** (6:52), 1920x1080, 30 fps, H.264 + AAC — gate ✓; 32 scenes
    (22 FactCard, 7 BigNumber, Timeline, Question, Answer), 7 chapters; voice + render ≈ 8 min.
  - Short: **69.2 s**, 1080x1920, 30 fps, H.264 + AAC — gate ✓ (60 < d < 90); 155 words.
    Kokoro speaks ≈ 2.45 words/s, faster than the 2.2 estimate: to reach the 80 s target
    the word range/estimate needs calibrating (Shorts target 150–175 words for now).
- Fixed after visual review: ordinals ("18th") no longer become BigNumbers; the model's
  "(155 words)" note is stripped before narration; portrait scene content starts below the
  watermark. Known gap: too many FactCards in long videos → Stage D scene types.

## Checkpoint 3 — 1 Dec 2026 (Stage D: 25 scene types)

Tested:
- Registry of all 25 types with strict props (`scene_plan.py`): charts need a source note,
  rankings a metric, maps only Natural Earth country names (aliases: USA, UK…), size /
  distance / cross-section / orbit scenes state "to scale" or "Not to scale", diagrams say
  "Simplified diagram", PortraitCard has no image field (never a generated face),
  ImageReveal needs a job-local file and a credit.
- Remotion components (`video/src/scenes.tsx`, `scenes2.tsx`): every type in 9:16 and 16:9;
  maps with d3-geo + world-atlas (Natural Earth I projection, bundled). FactCard has three
  layouts that alternate.
- Planner rules (verbatim text only): MythVsFact, QuoteCard (named speaker + quotation),
  ProcessFlow (first/then/finally), SplitScreen (while/whereas), MapZoom/WorldMap (countries),
  Ranking (#5..#1 items), Counter (number + unit), BigNumber, Timeline, ObjectAnimation
  icons; no two identical special types in a row.
- `video/stills.mjs` + `remotion.render_stills()`: one bundle, still frames through the real
  composition. Test renders all 25 types in both formats (50 stills) and checks each differs
  from an empty backdrop. Visual contact sheets reviewed.
- Calibration: words_per_second 2.4 (measured 2.45), Shorts target 170–190 words;
  second_sources 5.
- Suite: 192 passed, ruff clean.

Implemented, not used by the planner yet (need data the narration alone does not give):
BarChart, LineChart, PieChart, SizeComparison, DistanceComparison, ScientificDiagram,
CrossSection, OrbitAnimation, PortraitCard, ImageReveal. They need an evidence-checked data
step (numbers from claims/sources) — part of Stage E.

Dashboard (tested: API test + frontend build/tests): the Calendar page and the home page
show the topics.json plan instead of the old xlsx calendar — month view, WHO…WHY chips,
research status, "▶ Make videos" (POST /api/topics/{id}/make → `produce_topic`: pair,
shared research, both scripts, evidence check), then Short / Long links with their state.
Old calendar API and data stay for the three earlier jobs (legacy path).

Not started: Stages E–H.

## Checkpoint 4 — 1 Dec 2026 (captions, sources, second pair run)

Tested:
- Captions lower: Shorts `subtitles.margin_v` 600 → 420 px; 16:9 scene content ends 300 px
  above the bottom so subtitles never cover graphics (owner feedback: text covered content).
- Script writer words claims like the source sentences (same names/numbers/key words).
- Bug fixed: Wikipedia lists DOIs URL-encoded and Crossref lookups double-encoded them (every
  cited paper → 404). Each DOI now counts as its own independent source; titles decoded.
  Live: black-holes research finds 5 second sources (NSF + 4 papers) instead of 1.
- Decades ("1960s") count as timeline years; icon scenes every second plain card.
- Second pair run (test folder, `claude-test` approvals): Short **86.9 s** ✓, long
  **419.3 s** ✓; long scenes 20 FactCard / 5 ObjectAnimation / 2 Counter / Timeline /
  BigNumber / Q / A. Short still all FactCards (fixed rules above, not yet re-rendered).
- Evidence on those (older) scripts with the new sources: short 1/2, long 3/22 verified →
  still insufficient: new scripts must be drafted with the new research to benefit.
- Suite: see test log.

## Checkpoint 5 — 1 Dec 2026 (thumbnails, master prompt §17)

Tested: `thumbnails.py` + `video/src/Thumbnail.tsx` (5 templates, 3840x2160 and 2160x3840,
JPG < 2 MB), LLM headline proposals with strict rules (2–5 words, script words only, no
clickbait, not the title) + rule-based fallback, heroes reused from the scene plan
(icon/map/number with label/monogram/split/question), height-aware text fitting mirrored in
QA, QA (resolution, format, size, fit, small-preview legibility, WCAG contrast, logo,
licensing, similarity to earlier thumbnails via dHash), 3 horizontal candidates + 1
vertical, best valid one chosen, alternatives kept; history in data/thumbnails/history.json.
Export makes them automatically (fallback: cover). CLI `faceless thumbnails JOB`.
First real use: "Who Invented the Modern Shopping Mall?" (chosen: "First True Modern Mall",
mall illustration). Suite: 208 passed.
Not yet: performance-based template selection (needs YouTube analytics, Stage G); licensed
archival portraits for WHO thumbnails (ImageReveal path exists, no automatic search yet).

## Checkpoint 6 — 1 Dec 2026 (V2 master prompt: Phases 0, 1, 5, 6, 7-9 partly)

Spec V2: `5wknow-master/5wknow-master/MASTER_IMPLEMENTATION_V2.md`. Requirement status:
`docs/IMPLEMENTATION_CHECKLIST.md` (authoritative). Work is on local branch `5wknow-studio`.

- Phase 0: upgrade branch `origin/5wknow-studio-upgrade` (`daf017b`) reviewed, **not merged**
  (its URL encoder had a pasted-code bug); its ideas re-implemented with tests. Baseline
  210 passed. Disk 99 % full (5.9 GB free).
- Phase 1 (tested): evidence V2 (`quantities.py`, passage-level `evidence.assess`,
  negation/causation/contradiction, uncovered names); evidence tied to script+research
  hash, stale detection, owner acceptance, combined pair status; question validation for
  every path, near-duplicates, question change archives the old pair; concurrency-safe
  pair creation + `reconcile_pairs`; export: publishable texts only, `youtube-title.txt`,
  `UPLOAD-CHECKLIST.txt`, URL sanitising, 5000-byte limit, canonical master symlink;
  atomic versioned thumbnails; storage guard/forecast/cleanup/backup/restore.
- Phase 5 (tested): durable queue `taskqueue.py` (leases, heartbeats, retries, dead letter,
  pause, cancel, emergency stop, idempotency, dependencies), real SIGKILL recovery test,
  `automation.py` (modes, daily orchestration, autopilot rules, scheduler tick, reserve),
  `schedule.py` (Europe/Rome, DST gap/fold, long first + Short 45 min later).
- Phase 6: `qa.py` QA manifest (hard/warn/review, not_run never passes, FFmpeg
  black/freeze/silence scans).
- Phases 8–9: `publishing.py` (dry run, manual URL recording, needs_check, missed slots,
  live gated and not implemented), `analytics.py` (validated all-or-nothing imports,
  snapshot history, revenue actual vs forecast), `reports.py` weekly report.
- API `studio_api.py` + CLI `cli_studio.py` (same functions); server starts the worker and a
  scheduler thread that acts only when the owner enables it.
- Frontend: sidebar shell, brand tokens, light/dark; pages Studio, Topics, Factory, Quality,
  Publishing, Insights, System (build OK, 14 frontend tests).
- Docs: ARCHITECTURE, OPERATIONS, SECURITY, PUBLISHING_SETUP, TROUBLESHOOTING, USER_GUIDE,
  API_REFERENCE (generated), IMPLEMENTATION_CHECKLIST, TEST_RESULTS; CLAUDE.md updated.

Effects on existing jobs: their `evidence.json` files predate the hash → shown as
"stale" until the evidence check runs again; their export packages are in the old text
format until re-exported (`faceless export JOB`).

## Next step (start here)

1. Evidence-backed visual data layer (numbers only from verified claims) so the planner can
   use the 10 unused scene types (BarChart … ImageReveal).
2. Topic scoring with "unavailable" metrics + replacement suggestions for blocked topics.
3. Hook candidates (≥ 5) and title candidates (≥ 5) with rule-based scoring.
4. Acceptance A on one topic (needs evidence to pass), then benchmark (Acceptance G).
5. Deliberately broken sample videos for the black/frozen/silence QA tests.

## Known blockers / decisions for the owner

- Disk: 11 GB free; continuous production needs a retention policy and more space.
- Publishing APIs: YouTube default quota and unaudited-project restrictions, TikTok app
  audit — to confirm in Stage G; until then export packages only.
- Git: create a `5wknow` branch on the host before committing this work.

## Test log

- 2026-12-01: V2 session → 273 passed (see docs/TEST_RESULTS.md). Earlier: `pytest -q` → 145 passed (baseline); after Stage B → 171 passed; after
  B2/C → 181; after D → 192; after checkpoint 4 → 194 passed, ruff clean.
