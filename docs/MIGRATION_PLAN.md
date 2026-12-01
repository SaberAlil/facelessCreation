# 5WKnow — Migration plan

Goal: turn Faceless Studio into the 5WKnow factory of `5wknow-master/MASTER_PROMPT.md`
without breaking what works. Every stage is small, tested, reversible, and recorded in
`docs/PROGRESS_5WKNOW.md`.

## Principles

- **Legacy path stays** until the new one passes: the photo/stock-footage pipeline, the
  xlsx calendar and the dashboard keep working; new behaviour is opt-in per job until
  Stage F's acceptance run passes.
- **Zero cost, local first**: no new paid service, API or asset; `fivew` validators refuse
  paid settings at startup; `publish_enabled` stays false until the owner turns it on.
- **Fail closed**: missing evidence, rights or disclosure blocks a video; nothing is
  auto-approved that could not be verified.
- **One renderer**: Remotion (+ SVG, D3 modules as libraries) and FFmpeg. No Manim/Canvas.
- **Git**: work stays in the working tree of `faceless-studio`. Suggested before
  committing (run on the host): `git switch -c 5wknow` so this work lands on its own
  branch. Nothing is committed or pushed from the container (project rule).

## Stages and acceptance tests

| Stage | Content | Accepted when |
|---|---|---|
| **A** Audit | `docs/AUDIT.md`, baseline tests, hardware | ✅ done |
| **B** Config, calendar, gates | `fivew` config (zero-cost validators, publish off), duration gates 60<s<90 / 360≤l≤600 as single source of truth, `topics` table + idempotent `topics.json` import with revision history, `faceless topics import/day/status/revise`, banner slogan | ✅ done: boundary tests at 60/90/360/600, invalid-plan tests, real 1,975-topic import twice (idempotent) |
| **B2** Evidence gate | per-claim source map, ≥ 2 independent sources or documented primary source, quote/entailment check against cached source text, `research_status` = verified/insufficient; fail closed | unit tests with fixtures: unsupported claim blocks, two-source claim passes |
| **C** First pair | `faceless make TOPIC_ID` creates a linked short + long job from one topic and one evidence set; new scene-plan schema (versioned JSON: claims, chapters, scenes, planned vs measured frames, provenance, disclosure); first scene types (QuestionReveal, FactCard, BigNumber, Timeline, AnswerReveal, BrandOutro) as Remotion components for 9:16 and 16:9 | one representative topic renders a real short (60–90 s) and long (6–10 min) pair from verified evidence; ffprobe-measured durations recorded; chapters from real boundaries |
| **D** Scene library | remaining 19 types (charts, maps, comparisons, diagrams, MythVsFact, Quote/Portrait cards, ImageReveal…), each with prop schema, both layouts, fallback, render test | a render test per type in both formats; map/scale scenes state data source and units |
| **E** Unattended | research → scripts (short + long) → scene plan → TTS → alignment, daily orchestration with resume | one five-topic day produced end to end without manual steps (except blocked items) |
| **F** QA + reserve | QA manifest per artifact (schema, sources, licences, codecs, loudness, captions overflow, blank/frozen frames, duplicates, disclosures), retries with backoff, dead letters, disk retention, 7-day reserve | deliberately broken samples are blocked; reserve run of 3 days |
| **G** Publishing | dry-run publisher, scheduler (Europe/Rome, DST), idempotency keys; YouTube/TikTok adapters only via official APIs after confirming current free requirements; otherwise "blocked" + export package | dry-run schedule simulation incl. DST change; no real upload without owner enabling |
| **H** Docs + benchmark | full-duration integration test, throughput benchmark, troubleshooting, licence inventory | measured numbers in README |

## Data model changes

- Schema 3 (done): `topics` (unique date+category, original question, revisions JSON,
  status machine planned → … → published/failed/blocked), `events` log.
- Next (Stage C/F): `renders` (topic, format, file hash, measured duration, version),
  `quality_checks`, `publication_jobs` (platform+topic+format unique, idempotency key,
  lease, retries, remote id). Jobs keep their folders; topics link to jobs.

## Rollback

Every stage is additive: new tables, new settings with safe defaults, new modules.
Reverting a stage = reverting its files; the database keeps working because old code
ignores new tables (back-up taken before the first import:
`data/db/faceless.sqlite3` copy in the session scratchpad).
