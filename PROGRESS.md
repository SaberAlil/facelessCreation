# Progress

Branch: `gpu-devcontainer`. Nothing committed or pushed by the agent.

# Part 2: Faceless Studio application (started 26 Nov 2026)

Legend: [x] done and tested here · [~] implemented, tested only with mocks/fixtures · [ ] not done

Spec: `CLAUDE_CODE_FACELESS_STUDIO_RTX4050.md` (hardware addendum + original spec), supplied
in chat on 26 Nov 2026. All results below were produced on the target laptop inside the
dev container (RTX 4050 visible, NVENC working, Ollama with `qwen3:4b`).

> **Important: approvals in the test runs were made by the coding agent** (reviewer
> `claude-code (pipeline test)`, notes say TEST APPROVAL). They exercise the gates; they
> are not editorial approval. The sample research claims are deliberately unverified and
> the day-1 video must not be published before a human fact-check.

## Milestones

### Step 1 / M1: environment, bootstrap, CLI
- [x] Read-only environment inspection → `HARDWARE.md` "Detected"
- [x] Project layout: `backend/` (package `faceless_studio`), `frontend/`, `config/`, `content/`, `docs/`
- [x] Config: pydantic defaults = `config/default.yaml` (test enforces they match), `config/local.yaml`, `FACELESS__…` env
- [x] `doctor`: FFmpeg filters (libass etc.), **real NVENC test encode**, fonts, models, RAM/VRAM/disk, Ollama, Pexels, ComfyUI; install hints
- [x] SQLite state (jobs, transitions, stage runs, approvals, calendar, library), job ids, per-job dirs, exit codes
- [x] `new`, `list`, `status`, `resume`
- [x] Unit tests

### Step 2–3: providers and resource management
- [x] Cross-process GPU lock (`flock`; released if the holder dies; re-entrant), separate render lock
- [x] VRAM/RAM headroom checks (768 MiB / 3 GiB defaults), per-stage duration, peak RSS, sampled GPU memory, device, fallbacks recorded for every stage
- [x] Ollama: `keep_alive: 0`, unload **verified via `/api/ps`** (live: VRAM back to 74 MiB)
- [x] OOM handling: one retry with reduced settings (Ollama num_ctx 4096→2048 then CPU; ComfyUI 448x672/14 steps; Whisper small.en→base.en), no unbounded retries; simulated-OOM tests
- [x] Model ids and licenses verified (`LICENSES.md`)

### M2: calendar, research, scripts
- [x] CSV/XLSX import with header-row detection, column mapping, duplicate day/date/topic and empty-topic rejection, source row + original topic kept, select by day or date
- [x] Manual research workflow (`research init/add-source/add-claim/verify/show`), bounded public-URL `fetch` (no private hosts, no redirects followed)
- [x] `ManualScriptProvider` (.md/.txt/.json with claims + platform copy)
- [x] `OllamaScriptProvider`: prose draft (length feedback, ≤3 attempts) → JSON storyboard (schema validation, ≤3 attempts); strips leaked `<think>`; research passed as data; "INSUFFICIENT RESEARCH" path
- [x] Claim checks: unsourced/unknown-source/unverified claims flagged; **all LLM claims stay flagged** until a human clears them
- [x] `draft`, `review-script`, `approve-script` (hash of script + research; edits withdraw approval)
- [ ] The real 365-day `content/faceless_content_365_day_calendar.xlsx` was not provided; importer tested with generated XLSX files and the sample CSV

### M3: voice
- [x] Kokoro 82M (`af_heart`, Apache-2.0) on CPU, per-scene synthesis, cache by text/voice/speed/model, controlled pauses, two-pass loudness normalisation, real timing via ffprobe
- [x] User narration import; espeak-ng demo provider (marked demo, cannot pass final approval)

### M4: visual assets
- [x] Local licensed library with provenance (license required, commercial-use flag, creator, attribution, source URL, hash dedupe)
- [x] Original procedural graphics, 5 templates × 6 palettes, no repeats across neighbouring scenes
- [x] Scene matching, manual replacement, music selection, rights review (`confirm`/`reject`), asset-set approval
- [~] Pexels provider (official API, portrait preference, size cap, host allow-list) — tested with a mocked API only; no key available
- [~] ComfyUI provider (local API, license guard, GPU lock, VRAM check, `/free` after use, OOM retry, provenance) — mocked API only; needs ComfyUI + a checkpoint you choose

### M5: subtitles and rendering
- [x] faster-whisper `small.en` CPU INT8 word timestamps aligned to the **script text**; divergence report; approximate fallback (needs review); SRT import with validation; ASS styling in safe zones
- [x] FFmpeg render: frame-exact scene timing from narration, aspect-preserving crop / blurred pad, Ken Burns on stills, push-in on video, music ducking, loudness -14 LUFS / -1 dBTP, 1080x1920 30 fps yuv420p H.264/AAC faststart, 540x960 preview, dry run
- [x] NVENC chosen by a real probe encode, runtime failure → libx264 (tested by injecting a broken NVENC option)
- [x] Validation: streams, codec, size, fps, pixel format, A/V duration vs narration, faststart, full decode, loudness/true peak
- [x] Safe subprocess use: argument arrays, timeouts, escaped filter paths, `textfile=` for text, atomic writes

### M6: review, export, batch
- [x] `review` checklist, `approve-final` (refused while required checks fail; records hashes), `export` package
- [x] `batch` by dates or day range, `--dry-run`, `--limit`, `--resume`, `--concurrency` (default 1; renders always serial), stops at gates, $0 cost notice
- [x] Tracking CSV that keeps manually entered columns
- [x] `README.md` operational guide, `docs/walkthrough.md` (single video + weekly batch)
- [x] Cache by content hash; downstream invalidation; `cache stats/clean` (LRU, never touches job inputs/exports)

### M7: dashboard
- [x] FastAPI on loopback: Host check, `X-Faceless` header for mutations, CORS limited to the dev origin, file allow-list, single worker (serial GPU work), typed approvals
- [x] Angular 22 dashboard: calendar (import, create jobs), jobs, job page (stage runs with memory/device, run stages, script & research editing with claim flags, asset previews + rights, caption editor, preview/final players, checklist, approvals, export), system/doctor
- [~] UI tested with component tests and live HTTP checks through the dev proxy; **no browser click-through test** (no browser installed in the container)

## Test results (26 Nov 2026)

| Suite | Result |
|---|---|
| `cd backend && pytest -q` | **79 passed** (unit + FFmpeg integration with a labelled tone fixture) |
| `pytest -m models` (real Kokoro + faster-whisper) | 1 passed |
| `ruff check` | clean |
| `cd frontend && npx ng test --watch=false` | 5 passed |
| `npx ng build` | ok, 92 KB transfer size |

## Real runs on this laptop

| What | Result |
|---|---|
| Smoke video (`data/jobs/20261126-smoke-test-why-prices-en-b027`) | 15.9 s, Kokoro + Whisper + NVENC, all technical checks pass; final approval correctly **refused** (too short) |
| Full video, day 1 (`data/jobs/d001-20261126-why-prices-end-in-99-e92b/export/`) | 65.8 s, 7 scenes, 44 captions (91 % script match; "Manoj" heard as "Manage", captions keep the script spelling), -14.1 LUFS, -2.3 dBTP, NVENC, faststart, decode clean, **EXPORTED** (test approvals) |
| CPU fallback, full length | libx264 render 43.2 s, validation passes |
| Restart after failure | Simulated render crash → FAILED, earlier work kept, `resume` completes (test) |
| Ollama draft | `qwen3:4b` on GPU, 70–89 s, peak 3,220 MiB, unload verified; with unverified research it reports insufficient research; with verified research it wrote 152 words in one attempt |
| Batch | days 1–7: day 1 exported, days 2–7 created and stopped at DRAFT; re-run creates no duplicates |
| Benchmarks | 1 video 63.6 s; 7 videos 418.5 s, 0 failures (details in `HARDWARE.md`) |

## Known limitations

- **Qwen3 4B drafts need real editing.** In tests it invented a detail ("$2.95", not in the research) and garbled an example. Claims are flagged, but the fact-check is yours.
- Only original procedural graphics have been used in real renders. Real licensed footage, Pexels and ComfyUI images are implemented but not exercised end-to-end here.
- Kokoro mispronounces some names; check the audio, rephrase, or record your own narration (`voice --narration`).
- With user-recorded narration, scene boundaries are estimated by text share (captions are still Whisper-timed).
- Only ~7 GB RAM is free while the desktop runs; one process with both models peaks at ~3.3 GB. `--concurrency > 1` is not benchmarked.
- Peak RSS values are process high-water marks (upper bounds in long-running processes).
- GPL components (espeak-ng via misaki, phonemizer-fork; FFmpeg as a separate program) are fine for private use; review before distributing the software.
- misaki installs spaCy `en_core_web_sm` by itself on first use.
- `.env.example` was not edited (project rule: no `.env*` files). Add `PEXELS_API_KEY=` there yourself if you want Pexels.
- Platform monetisation eligibility, output quality and views are not guaranteed.

## Needs you

1. Fact-check `content/samples/day-001-research.json` (or replace it), then re-approve and re-export day 1 yourself, or delete that job.
2. Put the real calendar at `content/faceless_content_365_day_calendar.xlsx` and run `faceless calendar import … --dry-run` to check the detected columns.
3. Optional: Pexels key in `.env`; licensed footage/music via `faceless library add`.
4. Optional: ComfyUI: choose a commercially usable SD 1.5 checkpoint (download needs your approval), set `comfyui.*` in `config/local.yaml`, then run `faceless assets JOB --ai-images`.
5. Optional: approve a Chromium download (~150 MB) if you want browser end-to-end tests of the dashboard.
6. Dev container leftovers from Part 1: Claude Code sign-in and the rebuild-persistence check.

## Update 26 Nov 2026 (afternoon): automatic flow, Italian captions, AI images

Requested by the owner: clean slate, no manual scripts, Italian bottom captions, real
images, one command + dashboard.

- [x] Cleaned all jobs, the database and uploads (benchmarks in `data/bench` kept); imported `content/faceless_content_365_day_calendar.xlsx` (365 rows, sheet "365-day calendar", columns detected)
- [x] Research from the calendar's "Research / sources" column (`URL | fact`, one per line); pages fetched (public hosts only, relevant paragraphs); empty cell → Wikipedia lookup (urllib; Wikimedia blocks httpx clients; polite, one bounded retry on 429), weak articles filtered
- [x] `faceless make --day N|--days A-B|--from/--to|--topic` and `resume`: research → LLM draft → … stopping only at the three approvals; dashboard **Make video** (calendar) and **Run automatically** (job page)
- [x] Burned-in captions in Italian (`subtitles.burn_language: it`): sentence-level translation by `qwen3:4b`, timed to the English narration, cached; English kept as `captions.en.srt`; export has `JOB.it.srt` and `JOB.en.srt`
- [x] English scene headline drawn on photos/AI images/clips (top); original graphics keep their own text
- [x] ComfyUI on by default: SD 1.5 checkpoint downloaded (approved, 4.27 GB) to `models/comfyui/checkpoints/`, mounted read-only into the ComfyUI service (`.devcontainer/compose.yaml`), one reachability/checkpoint check per job, fallback to graphics
- [~] **AI images not tested live**: the ComfyUI container has not been built/started (needs the host). Tested with a mocked API only.
- [x] Live checks: Wikipedia lookups (IKEA, Costco, supermarkets); Italian captions with real Kokoro + Whisper + Qwen3 (41 captions, ≥0.66 s each, prices as "9,99 $"); preview render validated

Tests: backend **91 passed** (+1 model test), frontend 5 passed, ruff clean.

Known limitations of this round:
- Qwen3 4B Italian has small grammar slips (e.g. "die dollari" for "dieci dollari", "il primo cifra"). Correct them in the Captions tab before approving. A dedicated translation model (e.g. MarianMT opus-mt-en-it, ~300 MB) would be more accurate; not installed.
- Wikipedia is a weak, tertiary source and its search sometimes picks loosely related pages. Calendar URLs give far better scripts.
- Wikipedia rate-limits anonymous clients (HTTP 429 after many quick lookups).
- SD 1.5 base images are average quality and look AI-made; first ComfyUI image build downloads several GB on the host.

## Update 26 Nov 2026 (evening): simpler workflow, real photos, length limit

- [x] Pictures: Wikimedia Commons photos first (PD/CC0/CC BY only, credits recorded), AI images second, your uploads; **no generated graphics**; scenes without a picture block approval. Per scene: another photo / AI image / upload. Live check: day-1 IKEA test got 4 real IKEA store photos + 1 related shopping photo (6.4 s)
- [x] Script writer describes concrete photographable shots and names the subject in photo searches
- [x] No text on top of the video (overlay off); wide photos fill the frame (pan), panoramas get a blurred background
- [x] Subtitle language per video (en default, it, es, fr, de, pt, none) + default in Settings; changing it redoes only subtitles + video
- [x] 45–90 s enforced: length estimate (2.2 words/s + pauses) shown live while editing; scripts over ~86 s or under 45 s cannot be approved; narration sped up ≤ 8 % (pitch kept) if slightly long, otherwise a clear message naming the scenes to shorten. Live: 159-word draft → 75.7 s
- [x] One-click approvals (no typing); approving starts the next automatic steps; reviewer name set once
- [x] Dashboard redesign: Home (today, waiting for you, in progress), month calendar with search, 4-step video page with live progress, subtitle editor beside the player, Publish step with downloads and copy buttons, Settings + system check
- Tests: backend 97 passed (+1 model test), frontend 7 passed, ruff clean

## Update 26 Nov 2026 (night): Shorts-style editing (no stock-video keys needed)

- [x] Short scenes: the drafted narration is split into beats of whole sentences (8–18 words, long sentences cut at a comma), each with its own picture. Pause between scenes 250 ms
- [x] Cuts every ~3 s: still scenes over 4 s are cut into close-ups of the same picture (wide → upper close-up → lower close-up); wide photos get full-frame sweeps across the photo instead of blurred bars. Live IKEA re-run: 9 scenes → 22 shots in 71.9 s
- [x] Shorts captions: 1–3 words on one line, the spoken word highlighted in yellow (real Whisper word times; spread by length after edits or translation), quick pop-in. `subtitles.style: lines` restores classic subtitles
- [x] Openverse (free, no key) as second photo source after Commons: CC0 / public domain / CC BY only, creator + licence recorded, credits exported
- [x] Voice picker: 9 English Kokoro voices (American/British, female/male) per video + default in Settings, ▶ sample. Extra voice packs (~0.5 MB) download once from the same pinned Kokoro revision. Changing a video's voice redoes narration → subtitles → video only
- [x] Manual picture choices are dropped when the scene's text changes (e.g. after "Rewrite with AI")
- [x] AI images: stronger negative prompt, 28 steps, cfg 7 (SD 1.5 remains the quality limit)
- Tests: backend 104 passed (+1 model test), frontend 7 passed, ruff clean
- Not done: stock video (needs Pexels/Pixabay keys), background music (needs licensed tracks), larger script model (needs a download you approve)

## Update 30 Nov 2026: Pexels stock footage, concrete search terms, search per scene

- [x] Pexels (free key, `PEXELS_API_KEY` in `.env`, read by the app at startup; on by default when the key is set): portrait **videos** first, photos as fallback. Approach from github.com/gyoridavid/short-video-maker (MIT; ideas only, no code copied): short search terms in order, vertical files, clips at least as long as the scene (+1 s), nothing twice in a video. Added: file closest to 1080x1920 (full HD preferred), sharpness check, person check on the Pexels preview image before downloading and on two frames of each clip, bounded downloads per term, credits "Video by … on Pexels"
- [x] Per-scene source order: scenes that name something (IKEA, Black Friday: an all-caps word, a capitalised word after the first, or the topic's own name) keep your sources/Commons first; everyday scenes look in Pexels first
- [x] Script writer: exactly 3 short (1-3 word) filmable search terms per scene, best first, never abstract ideas, the name first only for named things, no people as the main subject
- [x] Pictures step: **⟳ Re-pick all pictures** button (picks every automatic picture again with the current sources and rules; uploads, 🔍 searches and ↻ choices are kept; asks before withdrawing approvals)
- [x] Channel renamed **5WKnow** (hashtags `#5WKnow #facts`); playful logo, YouTube banner and watermark in `content/brand/`. The logo is drawn top-left in every video (Remotion and FFmpeg), 200 px from the top so platform buttons, captions and badges stay clear; settings `render.watermark*` (`watermark: ""` turns it off)
- [x] 5W calendar: 5 videos per December day, one each for Who / What / Where / When / Why (new optional "W" column, shown as a chip in the Calendar page; up to 5 videos per date). Existing Ranked/Facts topics got the W that fits (24 Facts titles reworded to make it clear, sources unchanged; 1 Dec unchanged because its videos exist); 62 new Who/What/Where/When explainers, every Wikipedia title verified live. `content/faceless_calendar_5w.xlsx` (489 videos: 155 in December) imported; days 1–3 still link to the finished videos. The older `faceless_calendar_3_per_day.xlsx` is superseded
- [x] Long videos (YouTube, horizontal 16:9, 6-10 min): per-job option `shape: long` (dashboard ▭ Long on calendar rows / "Long video" for free topics; `faceless new --long`). The pipeline runs a long job with `Settings.for_shape("long")` (1920x1080, 360-600 s, 900-1200 words, 25-70 scenes, landscape Pexels, bottom subtitles, logo top-right); the script writer asks for 10-14 paragraphs in sections, longer beats (20-40 words per picture) and builds the storyboard in parts of 10 paragraphs (asked again when a part comes back short). Export: YouTube text + 1280x720 JPG thumbnail only. Live check: qwen3:4b wrote 977 words / 32 scenes, all with search terms, in ~6 min
- [x] Pictures step: 🔍 "Show instead…" box per scene (your words → best clip/photo, kept as a manual choice), "↻ Another" also tries Pexels, stock clips play in the preview
- Live Pexels check (30 Nov 2026, real key): 40 portrait videos per search term, nearly all full HD or larger; 4 scenes ("receipt printer", "supermarket checkout", "price tags", "shopping cart") each got a matching clip in 3-6 s including download, sharpness and person checks (1-2 clips tried per scene); no people in the foreground, hands only
- Tests: backend 137 passed (+1 model test; Pexels replaced by a local fake, no network), frontend 7 passed, ruff clean

## Update 29 Nov 2026 (late): 3 videos a day, Ranked and Facts formats

- [x] Calendar holds up to 3 videos per date (database schema 2: no UNIQUE on date; existing databases are migrated in place, rows kept). Optional "Series" column: `why` (default), `ranked`, `facts`. Batch / `make --from D --to D` prepare all videos of each date
- [x] Formats (`formats.py`): **Ranked** countdown #5 → #1 (the order is stated as the channel's own ranking; items and facts must come from the research) and **Facts** (5 facts written in the research). On-screen badge "#5" / "FACT 1" in the look's colour, popping in when each item starts (Remotion). Format picker on the video page; the series shows in the dashboard calendar
- [x] List formats read 3x longer source excerpts (max 4000 chars) and up to 6 sources
- [x] Fixed: calendar links with brackets (e.g. `wiki/Black_Friday_(shopping)`) were cut before the closing bracket, so the article was not found
- [x] December topic list: `content/december_2026_extra_topics.tsv` (31 Ranked + 31 Facts topics, none repeating the 365-day calendar) → `backend/scripts/build_three_per_day_calendar.py` → `content/faceless_calendar_3_per_day.xlsx` (427 videos: 93 in December, then 1 a day). Every Wikipedia article verified live (one missing title skipped); 40 Crossref papers kept after removing 17 irrelevant automatic matches (report: `content/december_2026_extra_sources_report.csv`). Imported into the app (database backed up first)
- Live drafts with qwen3:4b: "Ranking 5 pricing tricks from least to most sneaky" → hook + #5 decoy effect … #1 loss leader + payoff (172 words). "5 surprising facts about Black Friday" → 5 facts from the Wikipedia article (127 words; the model ran the facts together in one paragraph, now split per fact). Rankings that promised measured data ("most effective") were reworded: the model rightly refused to invent comparisons
- Tests: backend 132 passed (+1 model test), frontend 7 passed, ruff clean

## Update 29 Nov 2026 (night): no recognisable people in the foreground

- [x] Face check (OpenCV 5.1 + YuNet, MIT, 232 KB; ~70 ms per photo): a picture is skipped when a face would be ≥ 110 px tall in the video at the deepest close-up (`visuals.max_face_px`, 0 = off). Applies to Commons, Openverse and source-article photos, your library pictures picked automatically, and AI images (regenerated with a new seed, at most twice). Small faces in a crowd and people seen from behind pass
- [x] Commons photos with the "personality rights" restriction are never used
- [x] AI prompts: negative prompt adds portrait / close-up face / person in the foreground
- [x] Pictures step warns "recognisable person in the foreground" (e.g. on your uploads)
- Checked on the 49 library photos: flagged the woman with baskets (face 312 px), Steve Jobs portrait, a poster of a child; masked shoppers in the middle distance (98 px) pass. **Limit:** a face detector misses people in profile or with masks (one masked woman in profile in the foreground was not flagged); a person detector (NanoDet, Apache-2.0, ~4 MB) can be added if needed
- Tests: backend 121 passed (+1 model test), frontend 7 passed, ruff clean
- [x] **Person detector added** (NanoDet-Plus, OpenCV Zoo, Apache-2.0, 3.8 MB; ~50 ms per photo): a picture is also skipped when a person, in any view (profile, masked, from behind), would fill ≥ 50% of the screen height in the close-up (`visuals.max_person_frac`, 0 = off). On the 46 library photos it caught the masked woman in profile the face check missed (72%), a person cut off at the edge of an IKEA kitchen photo (73%), a woman seen from behind in an AI image (59%); shoppers in the middle distance pass (46%). The Pictures step warning now says why (face size or share of the screen)

## Update 29 Nov 2026 (evening): platform rules, fresh start

- Fresh start: both earlier videos (day 1 IKEA, day 2 supermarkets) deleted with their database records on request; calendar, photo library, caches and models kept; database backup in `data/backups/`
- Rules read from the platforms' own pages (the requested Medium article returned HTTP 403): YouTube GenAI disclosure, channel monetization (inauthentic / reused content) and spam policies; TikTok Community Guidelines (Integrity & Authenticity, effective 24 Sep 2026) and AI content page; Meta's AI labelling approach. Summary and sources in `backend/src/faceless_studio/compliance.py`
- [x] AI label checklist per platform in every export (`AI-LABELS.txt`, the post texts and the Publish step): **required** when the video uses AI images (our SDXL images are photorealistic), **recommended** for the synthetic narrator (not clearly covered by the rules), with where to set it in YouTube Studio / TikTok / Instagram
- [x] Variety between videos (YouTube: no "mass-produced, generic, repetitive" content): each video gets one of 5 looks (transition set, caption colour, capitals), never the same as the previous video, changeable on the video page; optional voice rotation (`channel.rotate_voices`)
- [x] Sensitive topics (money, health, law, politics): warning in the script check, the script writer is told to keep it general information with no expert persona or personal advice, and a "not … advice" line is added to the post texts
- Not built (offered, not chosen): "your angle" field before drafting, copy check against the sources, blocking AI images for scenes that name a real person
- Tests: backend 117 passed (+1 model test), frontend 7 passed, ruff clean

## Update 29 Nov 2026: Remotion renderer, sharp pictures, SDXL

- [x] Remotion renderer (`video/`, Remotion 4.0.544, default `render.engine: remotion`): smooth sub-pixel zoom/pan (landscape photos pan across their width, portrait ones zoom), close-ups land with a quick push, transitions between scenes (whip with motion blur, zoom, slide, fade; 0.33 s, centred on the narration boundary), Shorts captions in Montserrat ExtraBold with spring pop-in and the spoken word highlighted. Python computes every number (`remotion.py`); FFmpeg adds the normalised audio without re-encoding (crf 17). If Remotion cannot run, the FFmpeg renderer is used and the reason is recorded
- [x] Sharp pictures: Commons photos downloaded at 3840 px wide (was ~1600–1920, so landscape photos were enlarged 1.5–2.3x); photos, source photos and your library pictures are skipped when they would be enlarged more than 1.3x (`render.max_upscale`), checked again after download; close-ups only zoom as deep as the resolution allows; the Pictures step warns about small pictures
- [x] FFmpeg renderer quality: x264 crf 18 (was 20), NVENC cq 19 (was 21)
- [x] AI images: SDXL base 1.0 at 768x1344, 30 steps, cfg 6 (was SD 1.5 at 512x768). Out-of-memory retry at 3/4 size. Checkpoint downloaded and checksum verified; **not yet tested with ComfyUI** (the container was not running)
- Live IKEA test (copy of the job): every photo now ≥ 3840 px (no enlargement); full 1080x1920 Remotion render 69 s total (59 s Remotion) for 71.9 s of video, 22 shots, 8 transitions, all validation checks pass. Preview (540x960) 41 s
- Chrome libraries added to the Dockerfile; `setup.sh` installs `video/` and its headless Chrome
- Tests: backend 112 passed (+1 model test; includes a real Remotion render), frontend 7 passed, ruff clean

## Update 27 Nov 2026: photos from your sources, better photo choice

- [x] New first photo source `sources`: the photos shown in the job's Wikipedia source articles (any language wiki). Only files hosted on Commons are used, so each licence is checked with the same rule (CC0 / public domain / CC BY); local Wikipedia files (often non-free logos) and other websites are skipped. A source photo is used for a scene only if its title/description shares a word with the scene; otherwise the Commons search runs as before
- [x] Photo quality: minimum 1200 px (was 900), no panoramas or thin strips (aspect > 2.5), more non-photo titles skipped (wordmark, emblem, locator, banner, stamp, scan, document)
- [x] Best match instead of first hit: Commons and Openverse results are ranked by how many scene words their title/description contain (camera words like "wide shot" ignored)
- Live check: the IKEA and Gruen transfer articles give 7 free photos ≥ 1200 px (the IKEA article's other photos are CC BY-SA, so they are not used). IKEA job re-picked: 1 scene from the article, 7 from Commons search, 1 from your upload
- Tests: backend 107 passed (+1 model test), frontend 7 passed, ruff clean

# Part 1: Dev container

**Update 26 Nov 2026 09:04: `validate.sh` passed on the laptop inside the dev container
(PASS=22 FAIL=0 WARN=2 SKIP=1, report `data/validation/validate-20261126-090408.txt`):
RTX 4050 visible, real NVENC encode OK, Ollama reachable. `qwen3:4b` was pulled
afterwards. Remaining WARNs: Claude Code sign-in, rebuild-persistence check.**

Legend: ✅ done and tested · 🟡 done, needs the laptop to test · ⏳ manual step pending

## Checklist

| # | Step | Status |
|---|---|---|
| 1 | Inspect repo and README | ✅ `main` had `README.md` and an Angular `.gitignore` |
| 2 | Preserve files and Git history | ✅ new branch; README and `.gitignore` only appended to |
| 3 | Inspect host OS and hardware | ⏳ `host-check.sh` written; not run on the laptop |
| 4 | Docker and Compose installed | ⏳ checked by `host-check.sh` |
| 5 | NVIDIA Container Toolkit installed | ⏳ checked by `host-check.sh` and `detect-gpu.sh` |
| 6 | `.devcontainer/devcontainer.json` | ✅ |
| 7 | `.devcontainer/Dockerfile` | 🟡 lint-clean; image not built yet |
| 8 | `.devcontainer/compose.yaml` | ✅ `docker compose config` valid |
| 9 | `.devcontainer/setup.sh` | 🟡 lint-clean; runs on first container start |
| 10 | GPU passthrough | 🟡 `compose.gpu.yaml`, switched on by `detect-gpu.sh` |
| 11 | Persistent volumes (models, caches, assets) | 🟡 named volumes + `data/` bind mount |
| 12 | Ollama as separate service | 🟡 internal network only, no published port |
| 13 | Python virtual environment | 🟡 `~/.venvs/app` in a volume |
| 14 | Node.js 22 + Angular CLI | 🟡 |
| 15 | FFmpeg, eSpeak NG, system libraries | 🟡 |
| 16 | Forward ports 4200 and 8000 | ✅ in `devcontainer.json` |
| 17 | VS Code extensions and debugging | ✅ extensions + `.vscode/launch.json` |
| 18 | Claude Code in container | 🟡 installed in the image |
| 19 | Claude Code auth persists | 🟡 `claude-config` volume + `CLAUDE_CONFIG_DIR` |
| 20 | `.gitignore` | ✅ tested with `git check-ignore` |
| 21 | `.env.example` | ✅ no credentials |
| 22 | GPU access in container | ⏳ `validate.sh` |
| 23 | Real NVENC encode | ⏳ `validate.sh` |
| 24 | Ollama connectivity | ⏳ `validate.sh` |
| 25 | CPU fallback | ✅ libx264 path tested (see below) |
| 26 | Model cache permissions | ⏳ `validate.sh` |
| 27 | `HARDWARE.md` | ✅ (detected values pending) |
| 28 | `PROGRESS.md` | ✅ |
| 29 | README setup instructions | ✅ original text kept |
| 30 | Document results and manual steps | ✅ this file |

## Validation results (26 Nov 2026)

All tests below were **run in a cloud workspace** (Ubuntu 24.04, Docker 29.9,
no GPU, Docker Hub blocked), not on the laptop and not inside the dev container.

### Ran and passed

| Test | Result |
|---|---|
| `devcontainer.json`, `launch.json` parse as JSON | pass |
| `yamllint` on both Compose files | pass |
| `shellcheck` on all 7 scripts | pass (after fixes below) |
| `hadolint` on both Dockerfiles | pass (after fixes below) |
| `docker compose config`, CPU mode | valid; 0 GPU reservations; services `dev`, `ollama` |
| `docker compose config`, GPU mode (simulated with stub `nvidia-smi`) | valid; `dev` gets `gpu,compute,utility,video`; `ollama`, `comfyui` get `gpu,compute,utility` |
| `--profile comfyui` adds ComfyUI only when asked | pass |
| No privileged containers, no Docker socket mount | pass (checked in merged config) |
| Published ports | only ComfyUI, on `127.0.0.1:8188`; Ollama and dev publish none |
| Ollama settings in merged config | `KEEP_ALIVE=0`, `MAX_LOADED_MODELS=1`, `NUM_PARALLEL=1` |
| `detect-gpu.sh`, real (no GPU) | chose CPU mode: "nvidia-smi not found" |
| `detect-gpu.sh`, stubs: driver + `nvidia-ctk` | chose GPU mode |
| `detect-gpu.sh`, stubs: driver + `nvidia` Docker runtime only | chose GPU mode |
| `detect-gpu.sh`, stubs: driver but no toolkit | chose CPU mode: "NVIDIA Container Toolkit not found" |
| `FACELESS_FORCE_CPU=1` | chose CPU mode |
| `select-encoder.sh` (FFmpeg 6.1 with NVENC compiled in, no GPU) | real NVENC attempt failed → printed `libx264` |
| `VIDEO_ENCODER` override | respected |
| libx264 CPU fallback encode, 3 s 720p | pass: `codec=h264 duration=3.000000s size=1072345B` |
| `.gitignore`: `.env`, `compose.local.yaml`, `data/*.mp4`, `models/*.gguf` | ignored |
| `.gitignore`: `.env.example`, `.vscode/launch.json` | not ignored (committed) |
| Credential pattern scan of tracked files | nothing found |

### Issues found and fixed

1. **NVENC never selected on a GPU machine.** `ffmpeg -encoders | grep -q h264_nvenc`
   under `set -o pipefail` fails: `grep -q` exits on the first match and FFmpeg
   gets SIGPIPE. The test reported "no h264_nvenc" even though it was there, so
   `select-encoder.sh` would always have fallen back to libx264. Fixed by capturing
   the output first. The same pattern was removed from the Ollama checks in
   `validate.sh` and the Docker runtime check in `detect-gpu.sh`.
2. `validate.sh` crashed writing the persistence marker when the cache volume
   isn't mounted. It now skips that check outside the container.
3. Lint: `shellcheck` SC2015/SC1091 and `hadolint` DL3064 (false positive on
   `USERNAME`) / DL3066 handled.

### Not run (needs the laptop)

| Test | Why not run here |
|---|---|
| Build the dev image | Docker Hub is blocked from the cloud workspace |
| Open in VS Code Dev Containers | no VS Code / laptop access |
| `nvidia-smi` detects RTX 4050 in container | no GPU here |
| Real NVENC encode | no GPU here |
| Ollama reachable from dev container | Ollama image can't be pulled here |
| Qwen3 4B inference and unload after use | model not downloaded (needs approval) |
| Volume ownership and survival across rebuild | containers not started |
| Claude Code sign-in persists across rebuild | containers not started |

## Remaining manual steps (on the laptop)

1. `bash .devcontainer/host-check.sh` and paste the output into `HARDWARE.md`.
   If the NVIDIA Container Toolkit is missing, installing it changes the host:
   decide that yourself (NVIDIA's install guide), or keep CPU mode.
2. Open the repo in VS Code → **Dev Containers: Reopen in Container**.
3. In the container: `bash .devcontainer/validate.sh`.
4. Approve and pull the LLM (~2.5 GB), from the dev container:
   `curl http://ollama:11434/api/pull -d '{"model":"qwen3:4b"}'`
   then run `validate.sh` again for the inference and unload test.
5. Run `claude` and sign in.
6. **Dev Containers: Rebuild Container**, then `validate.sh` again: the
   persistence marker and the Claude sign-in should still be there.
7. Optional: `bash .devcontainer/install-ai-deps.sh` (Kokoro + Faster Whisper, CPU).
   Their models download on first use (Kokoro ~330 MB): that needs approval too.
8. Update this file with the results, then start on application features.
