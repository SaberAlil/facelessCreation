# 5WKnow — Repository audit (Stage A)

Audited 1 Dec 2026 on branch `faceless-studio` (HEAD `86e022d`, plus a large set of
uncommitted changes from the last sessions, preserved). Spec: `5wknow-master/MASTER_PROMPT.md`.
Evidence below comes from commands run in this container; hypotheses are marked as such.

## 1. Hardware and tools (measured)

| Item | Value |
|---|---|
| CPU | Intel i7-12700H, 20 threads |
| RAM | 15 GB (≈8 GB available with VS Code + servers running) |
| GPU | NVIDIA RTX 4050 Laptop, 6 GB VRAM, driver 595.99 |
| Disk | **444 GB volume, 98 % used, 11 GB free** — the main operational risk |
| OS | Debian 12 (dev container) |
| Python / Node / FFmpeg | 3.11.18 / 22.23.5 / 5.1.9 (GPL build, libx264, NVENC via driver) |
| Local models | Ollama `qwen3:4b`; Kokoro-82M TTS; faster-whisper `small.en`; YuNet + NanoDet (person checks); SDXL base 1.0 + SD 1.5 for optional ComfyUI |
| Remotion | 4.0.544 (`video/`), Chrome Headless Shell |

## 2. Baseline (measured)

| Command | Result |
|---|---|
| `cd backend && pytest -q` | **145 passed**, 1 deselected (needs real models), exit 0, ~3 min |
| `ruff check src tests scripts` | clean |
| `cd frontend && npm test` / `ng build` | 7 passed / builds |
| Remotion render, 81 s Short (IKEA job) | 1080x1920, rendered in 79 s on CPU |
| Remotion render, test long video | 1920x1080, validation ok (test clips) |
| Local LLM long script (qwen3:4b, 8k context) | 977 words / 32 scenes in ≈6 min, all scenes with search terms |

Existing videos: 3 Shorts exported (81 s, 65 s, 64 s), all inside the new 60–90 s gate.

## 3. Current architecture

```
calendar (xlsx/csv) ─┐
topics.json (new) ───┤→ jobs (SQLite + data/jobs/<id>/) 
                     │   research (calendar links / Wikipedia, cached) → research.json
                     │   script: local LLM (prose → beats → storyboard JSON) or your text
                     │   ── human gate: approve script (claims flagged until checked)
                     │   voice: Kokoro (local), real scene timing; fit to length gate
                     │   pictures per scene: library → source articles → Commons → Pexels
                     │       → Openverse → ComfyUI (optional); licence + person checks
                     │   ── human gate: approve pictures
                     │   captions: faster-whisper word timing (or approximate)
                     │   render: Remotion (motion, transitions, captions, badges,
                     │       watermark) or FFmpeg fallback; loudness-normalised mix
                     │   validation: codecs, size, fps, A/V, loudness, length gate
                     │   ── human gate: approve final
                     └→ export package: MP4, cover, SRT, platform texts, AI labels,
                         sources.json, metadata.json (manual upload; no publisher)
```

Interfaces: Typer CLI `faceless …`, FastAPI (`/api/*`, local only, CSRF header), Angular
dashboard (`make run`, port 4200). Settings: `config/default.yaml` (= code defaults) +
`config/local.yaml` + `FACELESS__SECTION__KEY` env vars; `.env` (git-ignored) for the
Pexels key. Job state is derived from stage input hashes + approvals.

Shapes: vertical Short (1080x1920) and horizontal long video (1920x1080, `shape: long`)
already share one pipeline (`Settings.for_shape`).

## 4. What already meets the spec

- Local-only, zero-cost runtime: Kokoro (Apache-2.0), faster-whisper (MIT), qwen3:4b
  (Apache-2.0), Remotion (free ≤ 3 employees), FFmpeg; Pexels/Commons/Openverse are free.
- Evidence handling: research.json with sources/claims; every LLM claim starts flagged;
  the script cannot be approved with unresolved flags; manual script mode needs no model.
- Licence filtering (CC0/PD/CC BY only), credits in exports, AI-label checklist per platform.
- Brand: logo, watermark (both renderers), profile picture, banner (now with the slogan).
- Atomic writes, stage hashes, verified GPU unload, CPU fallbacks.

## 5. Gaps against the spec (the work ahead)

| Spec area | Status |
|---|---|
| Duration gates 60 < short < 90, 360 ≤ long ≤ 600 | **Done in Stage B** (`fivew.short/long`, one source of truth, boundary tests) |
| topics.json calendar, 1,975 questions, revisions | **Done in Stage B** (`topics` table, `faceless topics …`) |
| Zero-cost / publish-off config checked at startup | **Done in Stage B** (`fivew` section validators) |
| Same topic → short + long pair automatically | Not yet: long and short are separate jobs |
| 25 animated scene types (charts, maps, timelines…) | Missing: visuals are photos/stock clips + one text-card graphic |
| Unattended research with ≥ 2 independent sources | Partial: Wikipedia + calendar links; no second-source check, no entailment check |
| Scene-plan JSON schema with claims, scenes, timings, provenance | Partial: `Script`, `AssetManifest`, `VoiceTiming` exist separately |
| Chapters from real section boundaries, long-video SRT, 16:9 thumbnail | Partial: SRT + cover exist; no chapters |
| QA manifest per artifact, blank/frozen-frame check, caption overflow | Partial: validation.json covers codecs/length/loudness |
| Scheduler, reserve, retries/dead-letter, leases | Missing (only `faceless batch`) |
| Publishing adapters (YouTube Data API, TikTok Content Posting API) | Missing: export package only (manual upload) |
| Analytics import | Missing (tracking CSV export only) |

## 6. Why Pexels / Wikimedia pictures are inconsistent

Evidence (from code and earlier live checks):
1. Selection is keyword search on 1–3 word terms written by a 4B model; nothing checks
   that the returned picture shows what the narration says (no image-text matching).
2. Each scene searches independently in up to six sources, so one video mixes Commons
   archive photos, Pexels stock video and Openverse photos with different styles, colour
   and framing.
3. Hard filters (no people in the foreground, sharpness, licence) remove the best matches
   first for many subjects, so later, weaker results are used.
4. Abstract subjects (economics, psychology, mathematics — most of topics.json) have no
   literal photo; searches fall back to generic imagery.

Hypothesis (not measured): a CLIP-style local relevance check would help, but for the new
plan's abstract science/history questions, generated diagrams, maps, charts and timelines
fit far better than any photo search. This is the spec's direction (scene library).

## 7. Renderer evaluation

| Option | Verdict |
|---|---|
| **Remotion + SVG (React)** | **Chosen.** Already installed and in production, deterministic, frame-accurate, responsive layouts, CPU rendering works. Licence: free for individuals / ≤ 3 employees (re-check if the team grows). |
| D3 modules (`d3-scale`, `d3-shape`, `d3-geo`) | Use as libraries inside Remotion for charts and map projections (ISC licence). No separate renderer. |
| World map data | Natural Earth (public domain) via `world-atlas` TopoJSON (ISC); bundled locally, no network at render time. |
| FFmpeg | Keep for muxing, normalisation, validation, fallback renderer. |
| Canvas | Not needed (SVG covers the scene types). |
| Manim | Rejected: second renderer, LaTeX/Cairo stack, slower; nothing it adds that SVG in Remotion cannot do for these scenes. |

## 8. Risks

1. **Disk**: 11 GB free. 10 renders/day ≈ 5 × (≈60 MB short + ≈400 MB long) ≈ 2.3 GB/day
   plus work files. Needs a retention policy (keep exports, delete work files) before
   continuous production, and ideally more free space.
2. **Throughput (estimate, to be benchmarked in Stage H)**: per topic ≈ 2 min short script
   + 6 min long script + voice + 2 renders (≈1.5 min short, est. 8–15 min long) ⇒ roughly
   20–30 min per topic, 2–2.5 h per day of 5 topics on this laptop.
3. **Fact verification**: a 4B local model cannot be the verifier. Unattended mode must
   fail closed (block) when a claim lacks two sources or a quote match; the owner reviews
   blocked items. Claims of full automatic verification would be false.
4. **Publishing**: as far as known (to be re-checked in Stage G): YouTube Data API uploads
   cost 1,600 quota units of a default 10,000/day (≈ 6 uploads/day, below the planned 10)
   and unaudited API projects can only upload private videos; TikTok's Content Posting API
   needs an app audit before public posts. Until those are granted for free, the system
   exports ready-to-upload packages and marks the platform "blocked".
5. **Remotion licence** changes if the business grows past 3 employees.
6. Git: the spec asks for a separate branch; the project rule says the developer commits
   and pushes from outside the container, so no branch was switched here (see
   MIGRATION_PLAN "Git").
