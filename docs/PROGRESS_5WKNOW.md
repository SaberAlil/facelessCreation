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

## Checkpoint 7 — 1 Dec 2026 (evidence-backed visual data layer)

Tested: `visual_data.py` builds BarChart, LineChart, PieChart, Size/DistanceComparison,
CrossSection, ScientificDiagram, OrbitAnimation and PortraitCard only from claims whose
current evidence is verified/primary (labels and numbers from the claim text, parsed with
`quantities.py`; ambiguous text → no scene). `visual_data.json` keeps claim, sources and
sites per scene; the planner prefers these scenes; the assets hash includes the verified
claim ids. All nine rendered through Remotion in both formats and reviewed; three render
issues fixed (scenes2.tsx). Suite: 289 passed. Live run: 0 data scenes (no comparable
verified numbers in the model's claims) — see checklist.

## Checkpoint 8 — 2 Dec 2026 (figures reach the script)

Tested: quantity questions pick figure paragraphs (figure sentence first); labels after
figures ("78.08% nitrogen"); short titles; claims linked to scenes by their figures;
false contradictions in value lists fixed (one-to-one rule). Live atmosphere run: the
script now states the composition figures; still no chart because the claim has only one
independent source (fail-closed). Suite: 293 passed.

## Checkpoint 9 — 2 Dec 2026 (second sources for figures)

Tested: rounding rule (written decimals, ≤ 0.5 %), ppm ↔ %, thin-space thousands; citation
following (`cited_urls`: paragraph / list item / table row → cite notes → URLs, incl.
shortened footnotes); `figure_sources` keeps only reputable, robots-allowed pages that state
the figures; `strengthen_evidence` adds them to both videos of a pair and re-checks; runs in
`produce_topic`. Live: citations found, but the cited pages were robots-blocked or
title-only papers, so no claim was confirmed (fail-closed). Suite: 298 passed.

## Checkpoint 10 — 2 Dec 2026 (real photos in animated videos, opt-in)

Tested: `photos.py` (option "photos", off by default, animated long videos only): photos only
where the narration names the thing, tied to the video (ambiguous names refused), PD/CC0/CC BY,
≤ 40 % of scenes, never adjacent; recognisable people refused except portraits of people who
died ≥ 20 years ago (owner decision 2 Dec 2026). Owner choices in `<job>/photos.json`; every
photo needs approval. ImageReveal layouts `full`/`print` with slow move, label, credit and an
owner-placed highlight. Pictures step controls (build + unit tests only, not seen in a
browser). Live on a scratch copy of the mall video: 3 photos of 29 scenes, preview rendered
(246 s, validation ok). Also fixed: unheard words overlapping captions (`_interpolate`).
Update (same day): Shorts too (≤ 3 photos); no white frame; the whole picture zooms by
transforms over the whole scene (largest step 1.26 → 0.12 px); labels are never the person's
name unless the file title says so; editing one photo no longer searches again.
Not done: documentary look (step 3), side-by-side comparison (step 4).

Object drawings (owner request, tested): `video/src/objects.tsx` replaces the 13 flat shapes
of ObjectAnimation and the thumbnails (same names); the rocking is now a slow push-in.
Existing videos keep the old drawings until their render inputs change.

## Checkpoint 11 — 3 Dec 2026 (subject photos, WHEN research, hooks, more drawings)

Tested:
- Research: subjects starting with the/a/an found no Wikipedia article (765 of 1,980 topics);
  `bare_subject`. A busy Wikipedia (429) is now reported (`RateLimited`), not "no source".
  Live, scratch data: the 2 Dec WHEN Short got 4 sources and a 179-word script in 449 s.
- Photos: besides named people and places, photos of the subject itself (Commons only).
  On by default for new 5WKnow jobs; ≤ 4 in a Short. Existing jobs keep their setting.
  Openverse refused: it returned an AI-generated image as a photo.
- Thumbnail hooks: ≤ 4 words / 24 characters, ranked (`hook_score`), category fallbacks.
- 49 drawings, ObjectRow and SceneryAnimation (7 moving landscapes): 27 scene types.
- Live renders of the rainforest pair (scratch): Short 84 s, 3 photos; long 431 s, 11 photos
  of 34 scenes. Afterwards fixed: landscape caption under the logo, captions cut to
  "For example", "Take" read as part of a name (tests + one still; pair not rendered again).
Known: unrelated NASA Europa Clipper page is source E1 of the rainforest long job; Instagram
caption "4:00%" for 40%; some photos are weak matches (clouds for medicine, dark forest);
photos on means autopilot stops at Pictures for owner review.

## Checkpoint 12 — 3 Dec 2026 (one click, series voices/colours, closing line, titles, sounds)

Owner decisions: one Confirm on the finished video also accepts facts without two independent
sources (contradicted facts still block); sound effects only, few; closing line as below.
Tested (`test_one_click.py`, live runs on a scratch copy, pages seen in a browser):
- `one_click.py` + `Pipeline.auto`: script and pictures are approved by reviewer "auto" after
  the checks; stops for no sources, contradicted facts, script errors after 2 rewrites, bad
  pictures, length, failed render. `confirm` = owner's decision (accepts evidence with a
  recorded reason, captions). `studio.one_click: false` = old step-by-step flow.
- Job option `style: 2` (new jobs; older videos keep theirs, so their hashes do not change):
  series voice (`fivew.voices`) and colour (`compliance.W_COLORS` = scenes.tsx ACCENT), closing
  line (`follow`, spoken + end card, `VoiceTiming.outro_start`), sounds (`sfx.py`), two more
  transitions, real photos. "Use the new style" button (`restyle`) for older videos.
- `titles.py`: proposals built from one script sentence, judged by the model, checked by rule
  (figures, names, dropped limiting words), ranked; owner may choose. Title = YouTube title,
  first TikTok line, opening text (HookReveal).
- `script_quality.py`: weak openings/endings/filler → ≤ 2 rewrites; garbled figures removed
  from post texts. 242 more drawings (`emoji_icons.py`, Fluent Emoji, MIT).
- Photos: dark, blurred, duplicate, chart-like and subject-only matches refused. Second sources
  that never name the subject refused. robots.txt read has a 10 s limit (a silent server had
  blocked a run for over 20 minutes).
Known: local-model titles and thumbnail hooks are sometimes flat; few free photos for some
subjects (reforestation: 3 of 31 scenes); the health disclaimer also matches "soil health";
nine videos of 29 Nov-1 Dec were already out of date from earlier rule changes.

## Checkpoint 13 — 3 Dec 2026 (web search, reading numbers, speed)

Tested (`test_speed_search.py`, live on a scratch copy):
- `websearch.py`: one search of the question per topic (DuckDuckGo HTML: robots.txt allows it,
  terms without a ban, read 3 Dec 2026; honest agent, 25 s spacing, month cache; a challenge =
  no search for an hour, never worked around). First 3 usable results (trusted sites first;
  social/shops/mirrors skipped, robots.txt respected). Notes "WEB:" = unknown site: two unknown
  sites alone never verify a claim. "History of …s" articles are found. Sources read side by side.
- `speech.py`: Roman numerals, ranges, units, abbreviations said as words (captions unchanged).
- Writer: answers forced into JSON lists (free text made qwen3 write ~1,600 words of reasoning,
  53-116 s); animated videos need only narration + post texts, claims are the narration's own
  sentences; long scripts by section; sentences about "the research" or with figures no source
  states are left out. Model kept loaded for script + titles + hooks (`llm.warm`).
- Side by side: voice + subtitles / titles + pictures; render / thumbnails; Short / long video
  (2 worker threads, progress per thread). Render: gradient instead of blur, up to 8 tabs,
  preset veryfast (66 → 42 s for one Short).
- Home warns when the AI ran on the processor. No card visible here no longer forces
  `num_gpu: 0` (Ollama is another container).
Known: claims still rarely reach two sources (wording check: Gothic pair 0 of 61); the small model
still makes mistakes (it called Peter Parler French). After a restart both containers lost the GPU
(NVML "Unknown Error"): restart them.

## Checkpoint 14 — 3 Dec 2026 (reset, answering the question)

- Reset by the owner: only the 20 videos of the topics of 1 and 2 Dec 2026 are kept (verified
  unchanged). Removed: d001-d004, the 3 Dec pair, unused library files and caches, benchmarks,
  old calendars and their two scripts, calendar rows. Database backup before the reset:
  `data/backups/faceless.sqlite3.before-reset-20261203`. Topics from 3 Dec on are "planned".
- `answers.py`: answering sentences found by rule and given to the writer; the script must state
  one of their names/dates/places, else rewritten (new search first), then a warning; the Confirm
  page shows the answer given. Related articles ("Microdrive") no longer count as the subject.
- Live, GPU (scratch): hard-disk pair: sources 5 s, Short 262 s start to finish while the long
  video was being made; answer "a team in San Jose led by Reynold Johnson". Long video not
  rendered (stopped at the owner's request). Full backend suite not run after the last change
  (related files: 112 + 52 tests passed).

## Checkpoint 15 — 3 Dec 2026 (no repeats, scripts about the W, still text)

- Text: no bounce in long subtitles, gentler in Shorts; settled text has no transform;
  `textRendering: geometricPrecision`; the title stops after landing (type-checked, not rendered).
- Scripts: `answers.facts` (sentences of the full sources chosen for the W, each once),
  `answers.plan` (roles per W, disjoint facts), long videos one paragraph per fact;
  `drop_repeats` compares meaning without the topic's words, `grounded` removes sentences not
  in the facts; the answer card is the scene that tells the answer. Live (GPU, copy): hard-disk
  long 971 words in 46 s, spacing effect long 922 words in 50 s. Related tests pass (69);
  full suite not run.

### Checkpoint 16 (2026-12-03): prepared scripts, 8-10 minute long videos

- `prepared.py` + `content/prepared/<topic id>.json` (sources, Short and long script, one
  Commons photo per scene): used instead of the local model when the question is the same;
  fact check, licence and people rules unchanged; Rewrite with AI still uses the model.
- New long videos: option `min_s` 480 (config `long.new_min_s`), 1200-1320 words; finished
  videos keep 360-600 s.
- Written by Claude for the owner's test: 2026-12-03 WHERE, WHEN, WHY. Scratch run up to the
  narration: long 8.0 / 9.5 / 8.0 min at natural speed, no contradicted facts, not rendered.
- 2026-12-04: render tabs capped at `render.remotion_concurrency` (now 2) and the local model
  unloaded before voice and render (long videos ran the machine out of memory).
- Prepared files for 2026-12-04, 05 and 06 (all five Ws): Shorts 146-184 words, long
  1196-1268 words, no contradicted facts in the lexical check; photos checked by the licence
  and people rules (two Aldrin photos refused and removed). 06 sources are mostly Wikipedia
  (other sites block the reader), so most facts show as single-source. Not rendered.
- Openings (TikTok views fell to 0-2): the hook card shows a photo from the first frame (the
  opening scene's own chosen photo, else the video's first photo, with credit); the hook text
  is the first spoken sentence (title only if that sentence is over 100 characters); the
  question label waits 3 s; no captions under the hook. Prompt: the first two sentences may
  not give the answer. Prepared Shorts 04-WHY … 06-WHERE got new tension-first openings.
  72 related tests pass, video code compiles; not rendered.

## Next step (start here)

1. Figures still lack readable second sources: add a small allowlisted set of open
   reference data pages (e.g. NASA planetary fact sheets, NOAA) searched by subject, and
   improve distance/size questions (Moon distance, largest planet).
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
