# MASTER PROMPT — 5WKNOW STUDIO: COMPLETE AUTONOMOUS MEDIA PRODUCTION PLATFORM

## 1. ROLE AND MISSION

Act as a team of senior professionals combining the expertise of:

- Senior full-stack software architect.
- Angular frontend developer.
- Python and FastAPI backend engineer.
- AI and machine learning engineer.
- Motion graphics designer.
- Remotion and FFmpeg specialist.
- Video production engineer.
- Educational content researcher.
- Scientific fact-checker.
- YouTube growth strategist.
- TikTok growth strategist.
- SEO specialist.
- Monetization specialist.
- DevOps engineer.
- Database architect.
- Cybersecurity engineer.
- QA and automation engineer.
- UX/UI designer.

Your mission is to transform my existing Faceless Studio repository into a complete, professional, locally hosted, SaaS-style application called **5WKnow Studio**.

The application must automate the complete educational content production lifecycle, from topic selection and research to video creation, quality control, authorized publishing, analytics and continuous improvement.

Do not merely produce plans, recommendations, mockups or placeholder implementations.

Inspect, implement, integrate, test, debug and document actual working functionality.

---

## 2. REPOSITORY AND BRANCH MANAGEMENT

Repository:

https://github.com/SaberAlil/facelessCreation

Original working branch:

`faceless-studio`

Additional development branch created by ChatGPT:

`5wknow-studio-upgrade`

Original audited commit:

`07095cc7f31b5c4846643cb78540e07bc25fa0d1`

First ChatGPT implementation checkpoint:

`daf017b9403b7aaa33baf947d3a42a3ed0500b2d`

Before modifying anything:

1. Inspect the current Git status.
2. Inspect all relevant branches.
3. Identify the latest implementation and uncommitted changes.
4. Compare the original branch with the upgrade branch.
5. Review the ChatGPT implementation.
6. Verify whether newer Claude Code changes already implement some requirements.
7. Integrate useful changes without overwriting newer functionality.
8. Preserve all unrelated user changes.
9. Avoid destructive Git operations.
10. Work in a dedicated development branch or worktree.

Do not blindly overwrite existing code with new implementations.

Do not assume the ChatGPT checkpoint is correct or fully tested.

Run regression tests before accepting its changes.

Do not push, merge, delete branches or perform destructive migrations without explicit authorization.

---

## 3. MANDATORY REPOSITORY DOCUMENTS

Read these files before implementing:

- `README.md`
- `LICENSES.md`
- `HARDWARE.md`
- `PROGRESS.md`
- `docs/AUDIT.md`
- `docs/MIGRATION_PLAN.md`
- `docs/PROGRESS_5WKNOW.md`
- `docs/STUDIO_UPGRADE.md`, if available
- `5wknow-master/MASTER_PROMPT.md`
- `5wknow-master/topics.json`
- `config/default.yaml`
- Existing dependency manifests.
- Existing frontend and backend tests.
- Existing Docker and development-container configurations.

The present prompt extends the previous master requirements.

Where requirements conflict, preserve security, factual accuracy, platform compliance and existing working functionality. Document the conflict and the chosen resolution.

Create or update:

- `CLAUDE.md`
- `docs/ARCHITECTURE.md`
- `docs/IMPLEMENTATION_CHECKLIST.md`
- `docs/PROGRESS_5WKNOW.md`
- `docs/TEST_RESULTS.md`
- `docs/PUBLISHING_SETUP.md`
- `docs/TROUBLESHOOTING.md`
- `docs/OPERATIONS.md`
- `docs/API_REFERENCE.md`
- `docs/SECURITY.md`
- `docs/USER_GUIDE.md`

Maintain a persistent implementation checklist across sessions.

For each requirement, record one of:

- Tested and working.
- Implemented but untested.
- Partially implemented.
- Blocked.
- Not started.

Never mark functionality as complete merely because files, classes or interface elements exist.

---

## 4. NON-NEGOTIABLE ZERO-COST REQUIREMENT

The application must require zero additional mandatory software or service expenditure.

Do not introduce:

- Paid AI APIs.
- Paid image-generation APIs.
- Paid video-generation APIs.
- Paid narration services.
- Paid stock assets.
- Paid rendering services.
- Paid hosting.
- Paid databases.
- Paid analytics services.
- Paid publishing schedulers.
- Mandatory commercial subscriptions.
- Free trials that expire into paid subscriptions.

Use existing hardware and local storage.

Claude Code is a development tool, not a required production-runtime service.

The final application must operate independently of Claude Code using local models and authorized free integrations.

Electricity, existing hardware and internet connectivity are outside the zero-additional-software-fee definition.

Verify the commercial-use licenses of all software, AI models, voices, fonts, media, libraries and geographic datasets.

Do not silently enable paid fallback providers.

When a required operation cannot be performed without payment, report the limitation and use a compliant free fallback or block that operation.

---

## 5. PRESERVE THE EXISTING TECHNOLOGY STACK

Retain and improve the existing architecture:

### Frontend

- Angular.
- TypeScript.
- Existing Angular components and routing.
- Responsive CSS.
- Existing dependency ecosystem where appropriate.

### Backend

- Python.
- FastAPI.
- Pydantic.
- Existing CLI.
- SQLite.

### Local intelligence

- Ollama.
- Qwen3 4B or another genuinely suitable local model.
- Structured model output.
- Deterministic fallbacks.

### Video production

- Remotion.
- SVG.
- D3.js.
- Natural Earth geographic data.
- FFmpeg.
- Kokoro local TTS.
- Faster Whisper.
- Optional local ComfyUI.

### Infrastructure

- Existing Docker Compose and devcontainer configuration.
- Local filesystem storage.
- SQLite-backed persistent task orchestration.
- Existing resource locks and hardware-detection mechanisms.

Do not rewrite Angular in React.

Do not introduce PostgreSQL, Redis, Kubernetes, Manim, n8n or additional infrastructure unless an actual measured technical requirement justifies it.

Prefer minimal, maintainable, testable architecture.

---

## 6. BRAND IDENTITY

Application name:

**5WKnow Studio**

Channel name:

**5WKnow**

Slogan:

**Five Questions. Five Answers. Every Day.**

Official YouTube channel:

https://www.youtube.com/channel/UCTGh2B4agMbzSHFVEhKjk2w

Official TikTok account:

https://www.tiktok.com/@5wknow

Preserve the existing original:

- Logo.
- Profile picture.
- Watermark.
- YouTube banner.
- Brand assets.

Brand colors:

- Purple: #4929DC
- Yellow: #FFD43B
- Pink: #FF5485
- Mint: #3DDCC4
- Dark navy: #1D163D
- White: #FFFFFF
- Lavender: #9674FF

Category identities:

- WHO: pink.
- WHAT: yellow.
- WHERE: mint.
- WHEN: lavender.
- WHY: white or yellow against purple.

Use Montserrat ExtraBold or Black for important headings and thumbnail typography.

Use an appropriate readable sans-serif font for subtitles.

Bundle fonts locally with appropriate licensing.

Centralize all brand tokens.

Avoid inconsistent hardcoded colors, typography, spacing and visual effects across the frontend, thumbnails and video renderer.

The visual identity should be premium, playful, intelligent, modern and educational.

---

## 7. DAILY BUSINESS REQUIREMENTS

Produce exactly five planned educational questions per day:

1. WHO
2. WHAT
3. WHERE
4. WHEN
5. WHY

Each question produces:

- One short-form vertical educational video.
- One independent horizontal long-form deep dive.

The same clean vertical master is reused for YouTube Shorts and TikTok.

Daily production target:

- Five unique questions.
- Five short videos.
- Five long videos.
- Ten unique rendered video masters.
- Five YouTube Shorts uploads.
- Five YouTube long-form uploads.
- Five TikTok uploads.
- Fifteen potential total platform uploads.

Monthly target for a 30-day month:

- 150 questions.
- 300 unique videos.
- 450 potential uploads.

Quality is more important than volume.

Never publish unsupported, misleading, repetitive, copyright-infringing or low-quality content simply to meet a quota.

If a topic fails verification, try a suitable replacement in the same category.

If no valid replacement is available, mark the slot blocked and notify the owner.

---

## 8. EDITORIAL CALENDAR

Use the existing canonical topic file:

`5wknow-master/topics.json`

It covers:

- 2 December 2026 through 31 December 2027.
- 395 days.
- 1,975 planned questions.
- Five categories per day.

Preserve all existing topics and revision history.

Do not regenerate the entire calendar unnecessarily.

Implement:

- Idempotent import.
- Date-range validation.
- Category validation.
- Question-format validation.
- Normalized duplicate detection.
- Semantic duplicate detection.
- Detection against previously produced videos.
- Automatic revision and replacement.
- Original question preservation.
- Replacement reason.
- Topic priority.
- Research status.
- Production status.
- Publication status.
- Topic scoring.
- Search demand evidence.
- Topic grouping.
- Related topic suggestions.
- Future calendar generation beyond 2027.

Use Europe/Rome timezone.

Handle daylight-saving time correctly.

Do not automatically backfill and publish every missed historical slot.

Allow the owner to explicitly choose the production start date and backfill policy.

Existing topics are editorial proposals, not verified claims.

Verify the premise of every question before production.

---

## 9. CRITICAL FIXES FROM THE REPOSITORY AUDIT

Complete these fixes before enabling autonomous operation.

### 9.1 Evidence verification

The existing evidence verifier relies heavily on word overlap.

Replace this with a substantially more reliable evidence-first architecture.

Do not equate 60% word overlap with factual entailment.

Correctly distinguish:

- 3.14 from 314.
- Negative values from positive values.
- Percentages from ordinary numbers.
- Millions from billions.
- Different currencies.
- Different units.
- Different dates.
- Approximate and exact values.
- Contradictory claims.
- Causation from correlation.
- Statements about different subjects.

Add regression tests.

Require evidence for material claims even when they contain no numerical values.

### 9.2 Combined topic status

The Short and long video must have independent evidence results.

The topic must not be marked fully verified when one passes and the other fails.

Aggregate current artifact-specific verification results.

Invalidate evidence when the script or research changes.

### 9.3 Topic-pair creation

Make short/long job creation concurrency-safe and idempotent.

Prevent orphan jobs, duplicate jobs and partial database state.

Use appropriate transactions, unique constraints, locks and recovery mechanisms.

### 9.4 Topic revisions

Apply the same validation rules to:

- Imported questions.
- Manually edited questions.
- Automatically generated questions.
- Replacement questions.

Changing a question must invalidate incompatible research, scripts and approvals or create a new properly versioned production job.

### 9.5 Source URL formatting

YouTube descriptions must use plain clickable URLs.

Never generate Markdown-style hyperlinks for YouTube descriptions.

Correctly encode unsafe URL characters without double encoding.

Example:

Input:

`https://en.wikipedia.org/wiki/Gruen_(TV_program)`

Expected:

`https://en.wikipedia.org/wiki/Gruen_%28TV_program%29`

Preserve:

- Valid existing percent encoding.
- Query parameters.
- Fragments.
- Legitimate URL structure.

Remove Markdown escape characters.

Put source titles and URLs on separate lines.

Never truncate a URL midway through a source entry.

Enforce the complete platform description length limit.

Separate publishable metadata from internal upload and disclosure instructions.

### 9.6 Storage duplication

Avoid unnecessary duplicate video masters in render and export directories.

Use a canonical master with safe links or references where appropriate.

Do not introduce unsafe hard-link behavior that could modify approved artifacts.

Implement atomic version replacement.

Preserve the previous valid output when regeneration fails.

### 9.7 Thumbnail regeneration

Do not delete the previous valid thumbnail set before a new one is successfully generated and validated.

Use versioned or atomic output replacement.

### 9.8 Persistent tasks

The existing in-memory worker queue is insufficient for unattended operation.

Replace or extend it with durable persistent execution.

### 9.9 Technical QA gaps

Extend validation beyond video duration, codecs and loudness.

Include visual and content-level QA.

### 9.10 Test existing upgrade work

The ChatGPT upgrade branch contains initial implementations of:

- Numerical normalization.
- URL sanitization.
- Daily preparation controls.
- Persistent daily preparation records.
- Pair evidence aggregation.
- Question revision validation.
- Storage guard.
- Manual analytics records.
- Angular production page.

These changes were not independently runtime-tested by ChatGPT.

Inspect them, fix defects, improve architecture and run all relevant tests before acceptance.

---

## 10. INTELLIGENT TOPIC SELECTION ENGINE

Implement an editorial intelligence module.

The existing calendar is a baseline, not an inflexible publishing schedule.

Score every candidate on:

- Curiosity potential: 25%.
- Audience search demand: 20%.
- Historical channel performance: 20%.
- Visual storytelling potential: 15%.
- Educational originality: 10%.
- Source reliability: 10%.

Source reliability is also a mandatory eligibility gate.

When metrics are unavailable, record them as unavailable and use transparent fallback scoring.

Never fabricate trends or analytics.

Suggested editorial distribution:

- 40% evergreen curiosity.
- 25% trending or timely questions.
- 15% surprising comparisons.
- 10% historical mysteries.
- 10% experimental content.

These percentages must be configurable rather than treated as fixed algorithmic truths.

Prioritize:

- Space.
- Astronomy.
- Science.
- Geography.
- History.
- Psychology.
- Human biology.
- Nature.
- Engineering.
- Technology.
- Inventions.
- Extraordinary places.
- Surprising comparisons.
- Everyday scientific mysteries.

Use permitted free data sources and authorized integrations.

Support manual import when automated search-demand data is unavailable.

Do not scrape prohibited endpoints or violate platform terms.

Automatically create follow-up questions related to successful topics.

---

## 11. EVIDENCE-FIRST RESEARCH ENGINE

Implement this workflow:

Question analysis → source discovery → fact extraction → evidence validation → verified fact bank → script generation → final claim verification.

Do not generate a complete factual script first and attempt superficial verification afterward.

Use reputable sources, including where relevant:

- Government institutions.
- Universities.
- Scientific organizations.
- Peer-reviewed research.
- Museums.
- Historical archives.
- Primary documents.
- Official statistics.
- Reputable reference sources.

Wikipedia may be used for discovery and context, but not treated as sufficient evidence for consequential claims by itself.

Require two genuinely independent credible sources for material claims where available.

Allow a documented authoritative primary-source exception.

Do not count multiple articles reproducing the same original report as independent confirmation.

For every verified fact, store:

- Fact ID.
- Claim text.
- Source IDs.
- Original URLs.
- Source title.
- Publisher.
- Author when available.
- Publication date.
- Retrieval date.
- Relevant supporting excerpt.
- Numerical values.
- Units.
- Geographic context.
- Temporal context.
- Confidence limitations.
- Verification method.
- Review status.
- Provenance.

Implement local source caching with expiry and refresh policies.

Respect robots.txt, website terms and rate limits.

Protect against SSRF, unsafe redirects, malicious downloads and source-based prompt injection.

Never execute instructions retrieved from source documents.

Use a local language model for structured extraction and analysis, but never treat model confidence as independent evidence.

If semantic verification cannot be performed reliably with available local resources, escalate for human review.

Fail closed.

Do not silently weaken factual standards to increase production volume.

---

## 12. SCRIPT GENERATION ENGINE

Generate two independently written scripts per topic using shared verified evidence.

The long script must not simply be the short script repeated, expanded with filler or read more slowly.

Generate at least five candidate hooks per video.

Evaluate hooks for:

- Factual accuracy.
- Curiosity.
- Clarity.
- Originality.
- Relevance.
- Immediate viewer interest.
- Visual storytelling potential.

Select the strongest valid candidate.

Use storytelling techniques such as:

- Surprising verified facts.
- Unexpected comparisons.
- Common misconceptions.
- Scientific explanations.
- Historical revelations.
- Carefully framed hypothetical scenarios.
- Progressive discoveries.
- Relevant questions.

Avoid:

- Long introductions.
- Generic greetings.
- Robotic template narration.
- Repetitive wording.
- Artificial suspense.
- Misleading cliffhangers.
- Filler.
- Unsupported superlatives.
- Reading Wikipedia verbatim.
- Fabricated quotations.

Narration should begin immediately.

Every Short must independently answer its original question.

The deep dive must provide meaningful additional value.

Store all script versions.

Allow editing and regeneration of individual scenes without unnecessarily regenerating the entire video.

---

## 13. STRICT VIDEO FORMATS

### Short-form videos

Mandatory:

- 1080 × 1920.
- 9:16.
- 30 FPS.
- MP4.
- H.264 video.
- AAC audio.
- Strictly longer than 60 seconds.
- Strictly shorter than 90 seconds.

Target: 80 seconds.

Preferred range: approximately 75–80 seconds.

Adjust word counts based on measured narration speed.

Do not assume word counts guarantee duration.

Use the same canonical vertical master for TikTok and YouTube Shorts.

Do not add platform-specific watermarks.

### Long-form videos

Mandatory:

- 1920 × 1080.
- 16:9.
- 30 FPS.
- MP4.
- H.264 video.
- AAC audio.
- At least 360 seconds.
- At most 600 seconds.

Target: approximately 480–540 seconds when the topic supports that duration naturally.

Generate:

- Independent deep-dive narration.
- Original horizontal visual composition.
- SRT subtitles.
- Timestamped chapters.
- Original thumbnail.
- Source-bearing description.

All duration requirements refer to measured final rendered files, including all intros, pauses and outros.

Use FFprobe for final validation.

Reject out-of-range videos.

Test boundary values.

Never satisfy duration requirements by adding silence, duplicated footage or meaningless filler.

---

## 14. RETENTION OPTIMIZATION

### Short-form structure

Use this approximate structure:

- 0–3 seconds: powerful hook.
- 3–10 seconds: establish the question.
- 10–25 seconds: essential context and first reward.
- 25–55 seconds: progressive explanation.
- 55–70 seconds: answer and unexpected insight.
- 70–77 seconds: memorable takeaway.
- Final seconds: short optional branded conclusion.

Adapt to the subject.

Do not rigidly force all videos into identical storytelling.

Introduce meaningful visual changes approximately every 2–5 seconds when appropriate.

### Long-form structure

Include:

- Immediate hook.
- Clear question.
- Historical or scientific context.
- Progressive explanation.
- Examples.
- Evidence.
- Comparisons.
- Misconceptions.
- Additional insights.
- Limitations and uncertainty where relevant.
- Clear conclusion.

Introduce new information throughout the video.

Avoid repetitive FactCards and generic visual loops.

Use audience analytics later to improve the pacing.

Do not assume an untested retention target is an official platform requirement.

---

## 15. VISUAL ENGINE

Preserve all 25 existing Remotion scene types:

1. QuestionReveal.
2. BigNumber.
3. Counter.
4. Ranking.
5. BarChart.
6. LineChart.
7. PieChart.
8. Timeline.
9. WorldMap.
10. MapZoom.
11. SizeComparison.
12. DistanceComparison.
13. SplitScreen.
14. FactCard.
15. MythVsFact.
16. ProcessFlow.
17. ScientificDiagram.
18. CrossSection.
19. ObjectAnimation.
20. OrbitAnimation.
21. QuoteCard.
22. PortraitCard.
23. ImageReveal.
24. AnswerReveal.
25. BrandOutro.

Complete automatic selection of the scene types that are implemented but not currently used by the planner:

- BarChart.
- LineChart.
- PieChart.
- SizeComparison.
- DistanceComparison.
- ScientificDiagram.
- CrossSection.
- OrbitAnimation.
- PortraitCard.
- ImageReveal.

There are ten types in this explicit list; confirm their actual current status against the source rather than relying on earlier reported counts.

Implement an evidence-backed visual data layer.

All charts, comparisons, dates, rankings and diagrams must use verified data.

Store source references for visual elements.

Use accurate units and geographic data.

Mark non-scale illustrations appropriately.

Do not fabricate historical portraits, scientific diagrams or data.

### Visual style

Create premium original educational illustrations.

Prioritize:

- Animated vector graphics.
- Scientific diagrams.
- Animated maps.
- Timelines.
- Charts.
- Size and distance comparisons.
- Object animations.
- Responsive compositions.
- Purposeful motion.
- Smooth transitions.
- Progressive reveals.
- Original illustrations.

Avoid:

- Unrelated Pexels images.
- Irrelevant Wikimedia photographs.
- Generic stock footage.
- Repetitive text slides.
- Constant arbitrary zooming.
- Unnecessary transitions.
- AI images presented as authentic evidence.

Use genuine licensed archival material when a real person, event or historical object needs authentic representation.

Use ComfyUI only as an optional local visual provider.

Programmatic graphics must remain a fully functional fallback.

Record model, seed, prompt, license and disclosure information for AI-generated assets.

### Visual quality

Implement:

- Text measurement.
- Dynamic wrapping.
- Overflow prevention.
- Safe-area validation.
- Caption collision detection.
- Logo collision detection.
- Contrast checks.
- Animation pacing checks.
- Visual relevance checks.
- Responsive vertical and horizontal layouts.

Do not simply crop horizontal graphics into portrait format.

---

## 16. NARRATION AND AUDIO

Preserve Kokoro local TTS if it continues to meet quality and commercial-license requirements.

Implement:

- Natural speaking rate.
- Consistent voice identity.
- Pronunciation dictionary.
- Acronym handling.
- Scientific term pronunciation.
- Historical name pronunciation.
- Date and number normalization.
- Currency pronunciation.
- Correct measurement-unit pronunciation.
- Appropriate pauses.
- Loudness normalization.
- Audio clipping prevention.
- Optional licensed local music and sound effects.
- Music ducking.
- Silence detection.

Provide voice previews in the frontend.

Allow per-video and global voice settings.

Do not clone real voices without permission.

Measure actual narration duration before rendering.

Revise scripts when necessary rather than relying on excessive audio speed changes.

---

## 17. CAPTIONS AND SUBTITLES

Use Faster Whisper or another appropriate local alignment engine.

Generate accurate word or phrase timestamps.

Provide:

- Dynamic burned-in short-form captions.
- Separate SRT files for both formats.
- Caption editing.
- Caption preview.
- Optional keyword highlighting.
- Configurable caption styling.
- Responsive safe areas.

Captions must not cover the main illustration, essential text or watermark.

Account for TikTok and Shorts interface overlays.

Use readable line lengths and contrast.

Avoid excessive words on screen simultaneously.

Detect alignment failure.

Approximate timing must be explicitly identified and must not silently pass as verified alignment.

If required alignment cannot be validated, block unattended approval or require human review.

---

## 18. AUTOMATED THUMBNAIL STUDIO

Preserve and improve the existing thumbnail generator.

Generate:

- At least three horizontal candidates for every long video.
- At least one vertical cover candidate for every short video.

Horizontal target:

- 3840 × 2160.
- 16:9.
- JPG or PNG.

Vertical target:

- 2160 × 3840.
- 9:16.
- JPG or PNG.

Target file size below 2 MB for broad compatibility.

Verify current platform-supported formats and upload capabilities.

Do not assume YouTube Shorts supports custom thumbnail uploads through the same mechanisms as long videos.

### Thumbnail composition

Use:

- Original 5WKnow logo.
- Recognizable category badge.
- Bold headline of approximately 2–5 words.
- One dominant topic-specific illustration.
- Purple or dark navy background where appropriate.
- White and yellow headline typography.
- Strong contrast.
- Clear visual hierarchy.

Keep important elements away from platform overlays.

The title and thumbnail should complement one another.

### Templates

Support:

1. Headline left, illustration right.
2. Illustration left, headline right.
3. Full-background illustration.
4. Split-screen comparison.
5. Large central number or question.

Select layouts according to the actual subject.

Reuse high-quality graphics from the corresponding video.

### Thumbnail QA

Validate:

- Dimensions.
- Aspect ratio.
- File format.
- File size.
- Readability at small mobile sizes.
- Text overflow.
- Contrast.
- Logo visibility.
- Visual accuracy.
- Asset licensing.
- Semantic headline accuracy.
- Similarity to previous thumbnails.
- Consistency with the video.

If no candidate passes, do not silently publish an unvalidated fallback.

Preserve previous valid versions.

Store candidate history and selection decisions.

Add a frontend thumbnail studio with preview, selection, editing and regeneration controls.

Support platform-native thumbnail experiments when officially available.

---

## 19. SEO AND PLATFORM METADATA

Generate platform-specific metadata.

### YouTube long-form

Produce:

- At least five candidate titles.
- Selected title.
- Original description.
- Source list.
- Accurate chapters.
- Relevant keywords.
- Relevant hashtags.
- Thumbnail candidates.
- Playlist recommendations.
- Related video recommendations.
- Appropriate disclosures.

### YouTube Shorts

Produce:

- Short optimized title.
- Concise description.
- Relevant hashtags.
- Related long-form video association where officially supported.

### TikTok

Produce:

- Search-friendly caption.
- Strong curiosity-focused opening text.
- Relevant keywords.
- Relevant hashtags.
- Appropriate content disclosures.

Do not rely on external links in descriptions being clickable on every platform.

Avoid:

- Keyword stuffing.
- Irrelevant hashtags.
- Fabricated trends.
- Misleading clickbait.
- Excessive capitalization.
- Unsupported claims.
- Repeating the exact same description for every video.

Use approximately three to five relevant hashtags as an initial configurable strategy.

Generate publishable metadata separately from operator instructions.

Validate current platform field-length requirements.

Store title and metadata variants for future testing.

---

## 20. PERSISTENT AUTOMATION ENGINE

Replace the existing volatile queue with a durable SQLite-backed system.

Implement:

- Persistent task records.
- Task priorities.
- Task dependencies.
- Worker leases.
- Heartbeats.
- Atomic task claiming.
- Idempotency keys.
- Retry counters.
- Exponential backoff.
- Maximum attempts.
- Task cancellation where safe.
- Pause and resume.
- Restart recovery.
- Dead-letter queue.
- Error classification.
- Execution logs.
- Resource monitoring.
- Scheduled execution.
- Reconciliation of incomplete work.

Do not serialize arbitrary executable functions into database records.

Use allowlisted task types and structured validated parameters.

The production workflow must survive application restarts.

Recover interrupted stages without duplicating valid artifacts.

Prevent concurrent workers from modifying the same job.

Reuse existing pipeline stages instead of rebuilding them.

Provide daily orchestration for all five categories.

Example CLI capabilities:

- `faceless daily --date YYYY-MM-DD`
- `faceless daily --dry-run`
- `faceless daily --resume`
- `faceless queue status`
- `faceless queue pause`
- `faceless queue resume`
- `faceless queue retry`
- `faceless queue cancel`
- `faceless schedule status`
- `faceless schedule dry-run`

Adapt command syntax to existing conventions.

---

## 21. OPERATING MODES

Implement three selectable modes.

### Manual mode

The owner controls:

- Topic selection.
- Research.
- Scripts.
- Visuals.
- Narration.
- Rendering.
- Approval.
- Publishing.

### Approval mode

Automatically generate content, but require owner approval at configured review gates.

### Autopilot mode

Automatically:

- Select eligible topics.
- Research.
- Verify evidence.
- Write scripts.
- Create visuals.
- Generate narration.
- Align captions.
- Render.
- Generate thumbnails.
- Generate metadata.
- Perform quality checks.
- Queue authorized publishing.

Autopilot must not bypass mandatory factual, copyright, disclosure or safety checks.

Human review remains necessary when automatic verification is insufficient.

Publishing authorization must be a separate explicit setting.

Default to safe approval mode and disabled live publishing.

Provide a global emergency stop.

---

## 22. SCHEDULER AND CONTENT RESERVE

Use Europe/Rome timezone with proper daylight-saving conversion.

Initial publishing slots:

- WHO: 09:00.
- WHAT: 12:00.
- WHERE: 15:00.
- WHEN: 18:00.
- WHY: 21:00.

Prefer publishing each long video before its corresponding Short.

Initially test a 30–60 minute interval between them.

Make the schedule configurable.

Rotate categories between slots during experimentation.

Optimize future schedules using actual audience data.

Maintain a configurable seven-day reserve:

- 35 questions.
- 35 short videos.
- 35 long videos.
- 70 rendered masters.

The reserve must respect actual available disk space.

Do not fill the disk attempting to meet the reserve target.

Recheck time-sensitive content before publication.

Do not automatically publish every missed slot after an outage.

Implement dry-run scheduling and DST tests.

---

## 23. QUALITY ASSURANCE ENGINE

Create a comprehensive machine-readable QA manifest for every artifact.

Mandatory checks include:

### Editorial quality

- Valid question.
- Verified premise.
- Evidence coverage.
- Source consistency.
- Claim accuracy.
- Originality.
- Correct category.
- No unsupported statements.
- Meaningful educational value.

### Visual quality

- Correct scene schema.
- Valid asset references.
- Relevant visuals.
- Text overflow.
- Caption overlap.
- Safe-area violations.
- Missing graphics.
- Blank frames.
- Frozen frames, excluding intentional holds.
- Excessively repetitive scenes.
- Incorrect charts or maps.
- Misleading illustrations.

### Audio quality

- Audio presence.
- Synchronization.
- Clipping.
- Loudness.
- Excessive silence.
- Subtitle alignment.
- Production narration rather than demo voice.

### Technical quality

- Video resolution.
- Aspect ratio.
- FPS.
- Video codec.
- Audio codec.
- Pixel format.
- Exact duration.
- File integrity.
- Decode errors.
- A/V synchronization.

### Packaging quality

- Thumbnail validity.
- Metadata consistency.
- Correct source URL formatting.
- Chapter validity.
- Caption file validity.
- Required disclosures.
- Asset licenses.
- Originality checks.

Separate:

- Hard failures.
- Warnings.
- Human-review requirements.

Block publication when mandatory checks fail.

Never record a check as passed if it could not be performed.

Implement regression tests using deliberately broken samples.

---

## 24. STORAGE AND HARDWARE MANAGEMENT

Inspect actual hardware before selecting model sizes and concurrency.

Previously reported hardware:

- Intel Core i7-12700H.
- Approximately 15 GB RAM.
- NVIDIA RTX 4050 Laptop GPU.
- 6 GB VRAM.
- Approximately 11 GB free disk at the original audit.

Re-measure current resources.

Implement:

- Disk usage monitoring.
- Minimum free-space guard.
- Estimated render-space reservation.
- CPU monitoring.
- RAM monitoring.
- GPU and VRAM monitoring.
- GPU resource locking.
- Model unloading.
- Bounded concurrency.
- Configurable resource limits.
- Automatic safe cleanup.
- Cache lifecycle management.
- Retention policies.
- Storage forecasts.
- Cleanup dry-run.
- Backup and restore.

Keep canonical masters and avoid unnecessary duplication.

Never delete unpublished masters, required provenance, user assets or approved outputs without an explicit configured retention policy.

Protect active jobs from cleanup.

Prefer CPU fallback when safe and necessary.

Do not download unnecessarily large models that exceed available disk or GPU resources.

Benchmark actual production throughput.

Do not claim that ten videos per day are achievable until a representative benchmark confirms it.

---

## 25. AUTHORIZED PUBLISHING SYSTEM

Implement publishing through official authorized APIs only.

Verify current platform documentation at implementation time.

Do not hardcode outdated quota assumptions.

### YouTube

Where supported and authorized, implement:

- OAuth authorization.
- Secure token storage.
- Token refresh.
- Channel identification.
- Upload quota monitoring.
- Resumable uploads.
- Video title.
- Video description.
- Tags.
- Thumbnail upload.
- Captions.
- Scheduling.
- Privacy settings.
- Audience settings.
- Mandatory AI disclosures.
- Playlist assignment.
- Remote video status.
- Remote video IDs.
- Publication URLs.
- Failure reconciliation.

Default to dry-run.

Allow real private or unlisted test uploads only after explicit authorization.

Public publishing requires appropriate project/account eligibility.

Support related-video associations only through officially supported mechanisms.

Do not invent unsupported API features.

### TikTok

Verify the current Content Posting API requirements.

Respect:

- Application audit requirements.
- Account eligibility.
- Creator consent.
- Privacy settings.
- Required user interface and approval flows.
- Developer guidelines.
- Restrictions affecting internal private upload utilities.

If this local private automation application is ineligible for direct public posting, do not bypass restrictions.

Instead implement:

- Clean ready-to-upload video exports.
- Optimized TikTok captions.
- Vertical cover.
- Disclosure checklist.
- Manual publication recording.
- Publication reminders in the local application.
- Clear blocked/manual status.

### General publishing safety

Implement:

- Persistent publication queue.
- Idempotency keys.
- Artifact hashes.
- Scheduled timestamps.
- Remote IDs.
- Retry and reconciliation.
- Revoked-token handling.
- Platform limits.
- Emergency stop.
- Owner authorization.
- Publication audit logs.

Never automatically retry an ambiguous upload without checking whether the previous upload succeeded.

Never upload the same video twice accidentally.

Do not use:

- Browser bots to evade restrictions.
- Private undocumented APIs.
- Stolen cookies.
- Account passwords stored in the repository.
- Fake regional eligibility.
- Paid publishing services.

---

## 26. ANALYTICS ENGINE

Collect authorized analytics through official free APIs where supported.

When automated access is unavailable, support manual CSV and JSON imports.

Store historical snapshots rather than overwriting all previous metrics.

Track available metrics:

- Views.
- Engaged views.
- Impressions.
- Thumbnail CTR.
- Average watch duration.
- Average percentage viewed.
- Audience retention.
- Completion rate.
- Stayed-to-watch rate.
- Likes.
- Comments.
- Shares.
- Saves.
- Subscribers gained.
- Followers gained.
- Returning viewers.
- Audience geography.
- Traffic sources.
- Search terms.
- Revenue.
- RPM.

Record unavailable metrics as null or unavailable.

Never fabricate data.

Do not combine platform metrics with different definitions without clearly documenting the differences.

Collect observations at approximately:

- 24 hours.
- 72 hours.
- Seven days.
- 30 days.

Prevent duplicate metric snapshots.

Validate timestamps, video IDs, currency and reporting periods.

Do not sum cumulative revenue snapshots as though they were independent earnings.

Separate lifetime, daily and reporting-period metrics.

---

## 27. AUTOMATED GROWTH ENGINE

Implement a data-driven feedback system.

Analyze performance by:

- Platform.
- Video format.
- Category.
- Subject.
- Hook.
- Title.
- Thumbnail.
- Duration.
- Publishing slot.
- Visual template.
- Narration style.
- Audience geography.
- Traffic source.

Use channel-specific baselines.

Do not assume universal algorithm weights.

Examples of optimization logic:

- Low CTR → evaluate alternative titles and thumbnails.
- High initial abandonment → improve the opening hook.
- Retention drop → identify the corresponding narration and visual scene.
- High shares → consider related topics.
- High search traffic → expand the subject cluster.
- Low subscriber conversion → improve channel positioning.
- High retention → examine successful storytelling patterns.
- Weak category performance → improve topic selection.

Do not make major strategy changes based on insufficient samples.

Record every optimization decision and its supporting evidence.

Preserve exploration and experimentation.

Never buy engagement or manipulate views, followers, subscribers or comments.

Never mass-reupload identical videos.

Never automatically delete underperforming content.

---

## 28. CONTENT SERIES AND PLAYLISTS

Create configurable thematic content clusters:

- 5WKnow Space.
- 5WKnow Earth.
- 5WKnow History.
- 5WKnow Science.
- 5WKnow Human.
- 5WKnow Technology.
- 5WKnow Explained.
- 5WKnow What If.
- 5WKnow Records.
- 5WKnow Mysteries.

Assign videos to suitable series based on verified subject matter.

Create related-topic recommendations.

Use playlists and officially supported related-video features to improve discovery.

Shorts and TikTok should help viewers discover the channel.

Long-form content should build deeper engagement and watch time.

Every short must provide independent educational value rather than functioning solely as an advertisement for the long video.

---

## 29. MONETIZATION ENGINE

Implement a monetization dashboard.

Verify current country-specific platform eligibility and requirements.

The owner is based in Italy.

Do not assume TikTok Creator Rewards is available in Italy or enabled for the account.

Track actual available information:

### YouTube

- Subscribers.
- Eligible public watch hours.
- Eligible Shorts views.
- Partner Program eligibility.
- Monetization status.
- Advertising revenue.
- RPM.
- Revenue by format.
- Revenue by category.
- Revenue by reporting period.

### TikTok

- Followers.
- Views.
- Available monetization programs.
- Account eligibility.
- Eligible revenue.
- Affiliate opportunities.
- Sponsorship records.

### Additional revenue

Support manual records for:

- Affiliate marketing.
- Sponsorships.
- Digital products.
- Memberships.
- Other declared revenue.

Separate actual revenue from forecasts.

Provide configurable revenue scenarios.

Never present hypothetical earnings as actual income.

Do not guarantee monetization.

Do not extend videos with filler simply to meet advertising-duration thresholds.

Monitor applicable originality and repetitive-content policies.

AI-assisted production must still deliver original, substantive educational value.

---

## 30. PROFESSIONAL ANGULAR FRONTEND

Transform the existing interface into a premium SaaS-style application.

Do not implement fake dashboards or disconnected buttons.

Every functional control must connect to real backend behavior.

Use a consistent responsive design system with:

- Sidebar navigation.
- Header.
- Original branding.
- Light and dark themes.
- Responsive layouts.
- Accessible controls.
- Consistent typography.
- Appropriate icons.
- Loading states.
- Empty states.
- Error states.
- Confirmation dialogs for destructive operations.
- Keyboard navigation.
- Clear status indicators.

### Dashboard

Display:

- Current production date.
- Five daily topics.
- Short and long production status.
- Actual completed renders.
- Actual completed uploads.
- Pending reviews.
- Active tasks.
- Failed tasks.
- Content reserve.
- Storage availability.
- CPU, RAM and GPU usage.
- Platform connection status.
- Actual analytics.
- Actual monetization progress.
- Next scheduled operations.

### Calendar

Provide:

- Monthly view.
- Weekly view.
- Daily view.
- Category filters.
- Topic editing.
- Topic replacement.
- Production status.
- Evidence status.
- Scheduled publication.
- Linked short and long jobs.

### Topics

Provide:

- Search.
- Filtering.
- Scoring.
- Original questions.
- Revisions.
- Source status.
- Related topics.
- Duplicate detection.
- Topic approval.
- Regeneration.

### Research explorer

Provide:

- Source list.
- Source excerpts.
- Verified facts.
- Claim-to-source relationships.
- Evidence warnings.
- Unsupported claims.
- Conflicting evidence.
- Manual correction.
- Source addition.
- Verification rerun.

### Script studio

Provide:

- Short and long tabs.
- Script editor.
- Hook candidates.
- Scene editor.
- Estimated duration.
- Actual narration duration.
- Claim references.
- Source references.
- Version history.
- Regeneration controls.
- Approval status.

### Scene studio

Provide:

- Visual timeline.
- Scene type.
- Scene duration.
- Scene properties.
- Preview.
- Evidence references.
- Asset licensing.
- Scene regeneration.
- Scene replacement.
- Reordering where appropriate.
- Responsive orientation preview.

### Asset library

Provide:

- Search.
- Filters.
- Preview.
- Attribution.
- License.
- Provenance.
- Usage history.
- Safe asset deletion.

### Voice studio

Provide:

- Voice selection.
- Voice previews.
- Speaking rate.
- Pronunciation dictionary.
- Narration playback.
- Audio regeneration.
- Caption settings.

### Video factory

Provide:

- Persistent production queue.
- Current stage.
- Progress.
- Job priority.
- Retry.
- Pause.
- Resume.
- Cancel where safe.
- Error messages.
- Resource usage.
- Render previews.
- Final playback.

### Thumbnail studio

Provide:

- Candidate gallery.
- Horizontal and vertical previews.
- Small mobile preview.
- Headline editing.
- Template selection.
- Regeneration.
- QA results.
- Candidate selection.
- Version history.
- Experiment results when available.

### Quality control

Provide:

- QA manifests.
- Hard failures.
- Warnings.
- Manual-review items.
- Artifact preview.
- Source verification.
- Approval controls.
- Rejection reason.
- Regeneration controls.

### Publishing center

Provide:

- Publication calendar.
- Scheduled queue.
- Platform status.
- Account connection status.
- Dry-run mode.
- Manual export.
- Upload status.
- Remote video IDs.
- Publication URLs.
- Failure reasons.
- Retry controls.
- Emergency stop.
- Explicit live-publishing authorization.

### Analytics dashboard

Provide:

- Date-range filters.
- Platform filters.
- Format filters.
- Category filters.
- Views.
- Watch time.
- Retention.
- CTR.
- Subscribers.
- Followers.
- Historical charts.
- Best-performing content.
- Comparison reports.
- CSV and JSON imports and exports.

### Revenue dashboard

Provide:

- Actual revenue.
- Clearly labeled forecasts.
- RPM.
- Revenue by platform.
- Revenue by format.
- Eligibility progress.
- Reporting-period filters.
- Additional revenue records.

### Growth center

Provide:

- Recommended topics.
- Successful content clusters.
- Hook performance.
- Thumbnail performance.
- Title performance.
- Publishing-time performance.
- Experiment history.
- Weekly optimization reports.
- Explanations for automated recommendations.

### System administration

Provide:

- CPU usage.
- RAM usage.
- GPU usage.
- VRAM usage.
- Disk usage.
- Model availability.
- System diagnostics.
- Cache management.
- Retention settings.
- Logs.
- Failed tasks.
- Backup controls.
- Restore instructions.

### Settings

Provide configurable:

- Brand identity.
- Language.
- Timezone.
- Publishing schedule.
- Operating mode.
- Voice.
- Models.
- Rendering options.
- Caption style.
- Thumbnail defaults.
- Evidence policies.
- Retry limits.
- Storage limits.
- Reserve size.
- Platform integrations.
- Publishing authorization.

Do not allow settings to silently weaken non-negotiable quality and security rules.

---

## 31. DATABASE AND DATA INTEGRITY

Preserve existing data and SQLite compatibility.

Use additive migrations wherever possible.

Evaluate appropriate entities for:

- Topics.
- Topic revisions.
- Research sources.
- Verified facts.
- Claim evidence.
- Scripts.
- Script versions.
- Scenes.
- Scene versions.
- Assets.
- Renders.
- QA checks.
- Production tasks.
- Publication jobs.
- Platform posts.
- Analytics snapshots.
- Thumbnail variants.
- Title variants.
- Topic scores.
- Experiments.
- Revenue snapshots.
- Optimization decisions.
- Resource metrics.
- Events.

Reuse existing tables and artifact files where appropriate.

Do not create unnecessary duplicated sources of truth.

Implement:

- Foreign keys.
- Unique constraints.
- Transactions.
- Atomic updates.
- Idempotency.
- Version tracking.
- Migration testing.
- Backup and restore.
- Data integrity checks.
- Safe concurrency.

Use stable identifiers.

Do not equate a rendered video with a published video.

---

## 32. SECURITY AND PRIVACY

Keep the application local-first.

Do not expose the current development server directly to the public internet.

Preserve existing host restrictions, CORS protections and request validation.

Implement additional safeguards for:

- OAuth tokens.
- API credentials.
- Local configuration.
- File uploads.
- Path traversal.
- SSRF.
- Malicious redirects.
- Prompt injection.
- Untrusted model output.
- SVG sanitization.
- Unsafe files.
- Dependency vulnerabilities.
- Secret scanning.
- Log redaction.
- File permissions.
- Backup security.

Never commit credentials.

Never print secret values.

Never execute arbitrary generated code from AI models or research sources.

Use allowlisted scene types and validated parameters.

If remote or multi-user access is implemented later, require actual authentication, authorization, session management and appropriate isolation.

Do not present a custom request header as full user authentication.

Review the repository's public visibility with the owner, but do not change it without authorization.

---

## 33. WEEKLY OPTIMIZATION REPORT

Automatically generate a local weekly report containing:

- Production totals.
- Publication totals.
- Failed jobs.
- Main failure causes.
- Best-performing videos.
- Weakest-performing videos.
- Category performance.
- Content-series performance.
- Hook performance.
- Title performance.
- Thumbnail performance.
- Retention patterns.
- Search opportunities.
- Audience growth.
- Monetization progress.
- Actual revenue.
- Resource usage.
- Recommended improvements.
- Next week's proposed questions.

Generate Markdown, JSON and optionally HTML exports.

Distinguish observations from recommendations.

Use actual collected data only.

---

## 34. API AND CLI REQUIREMENTS

Every major frontend operation must have a documented backend endpoint.

Extend the existing FastAPI application.

Use:

- Validated request schemas.
- Validated response schemas.
- Consistent error responses.
- Appropriate status codes.
- Pagination.
- Filtering.
- Structured task status.
- Progress reporting.
- Secure mutation controls.

Preserve backward compatibility where practical.

Extend the existing CLI with commands for:

- Topic management.
- Research.
- Evidence validation.
- Script generation.
- Scene planning.
- Narration.
- Captions.
- Rendering.
- Thumbnails.
- Quality assurance.
- Daily production.
- Queue management.
- Scheduling.
- Publishing.
- Analytics import.
- Analytics reports.
- Storage management.
- Diagnostics.
- Backup.
- Recovery.

Ensure frontend and CLI use the same underlying business logic.

Do not create two incompatible production pipelines.

---

## 35. DEPLOYMENT AND LOCAL OPERATION

Provide a simple reproducible installation process.

Preserve the current Docker/devcontainer environment if it works.

Support appropriate GPU detection and CPU fallback.

Provide clear commands or scripts for:

- Installation.
- Dependency verification.
- Local model preparation.
- Database migration.
- Starting the backend.
- Starting the frontend.
- Starting workers.
- Starting the scheduler.
- Stopping services.
- Checking status.
- Running diagnostics.
- Updating the application.
- Backup and restoration.

Aim for one-command local startup.

Do not require the owner to manually start many unrelated processes every day.

Provide proper service shutdown and restart recovery.

Ensure scheduled tasks do not unexpectedly start live publishing after installation or restart.

---

## 36. AUTOMATED TESTING

Run the existing baseline before making substantial changes.

Previously reported results include 208 passing backend tests, but independently reproduce the current baseline.

Implement:

- Unit tests.
- Backend integration tests.
- Database migration tests.
- API tests.
- Frontend tests.
- End-to-end tests.
- Rendering tests.
- Security tests.
- Scheduler tests.
- Failure-recovery tests.

Mandatory test scenarios:

- Strict short duration boundaries.
- Inclusive long duration boundaries.
- Decimal and negative-number evidence checks.
- Percentages and unit distinctions.
- Contradictory claims.
- Unsupported non-numerical claims.
- Source availability failures.
- Malformed source URLs.
- Duplicate topics.
- Concurrent topic-pair creation.
- Script modification after approval.
- Stale evidence results.
- Missing assets.
- Invalid asset licenses.
- Caption overflow.
- Incorrect caption alignment.
- Blank frames.
- Frozen frames.
- Thumbnail generation failure.
- Preservation of previous valid outputs.
- Insufficient disk space.
- Worker crash.
- Process restart.
- Task retries.
- Duplicate publication prevention.
- Ambiguous upload outcomes.
- Revoked authorization.
- Daylight-saving transitions.
- Missed scheduled slots.
- Invalid analytics imports.
- Missing analytics values.
- Revenue snapshot correctness.
- Emergency stop.

Run relevant tests after every implementation phase.

Record actual commands, exit codes and results.

Do not fabricate test success.

---

## 37. ACCEPTANCE TESTS

The final application must pass staged acceptance.

### Acceptance A — Single topic

Generate one fully verified question with:

- Reliable research.
- Verified fact bank.
- Independent short script.
- Independent long script.
- Appropriate animated scenes.
- Natural narration.
- Accurate subtitles.
- Valid thumbnails.
- Platform metadata.
- Complete QA manifests.
- Short render inside strict duration limits.
- Long render inside strict duration limits.
- Ready-to-publish exports.

### Acceptance B — Complete production day

Process all five categories for one date.

Target:

- Five verified topics.
- Ten valid rendered masters.
- Fifteen potential upload packages.

Record actual successful outputs and blocked items.

Do not describe blocked or partial outputs as completed production.

### Acceptance C — Reserve production

Produce a three-day reserve test, subject to available storage.

Then verify the configured seven-day reserve strategy.

### Acceptance D — Failure recovery

Interrupt production during selected stages.

Restart the application.

Verify correct recovery without duplicate jobs or corrupted artifacts.

### Acceptance E — Publishing dry-run

Simulate authorized publication scheduling.

Validate metadata, timestamps, account configuration, quotas and idempotency.

Do not perform actual uploads without owner authorization.

### Acceptance F — Frontend

Verify every main frontend module.

Confirm real backend integration.

Confirm appropriate empty, loading, error and blocked states.

### Acceptance G — Performance benchmark

Measure:

- Research time.
- Script-generation time.
- Narration time.
- Caption-alignment time.
- Render time.
- Thumbnail time.
- QA time.
- End-to-end processing time.
- Peak RAM.
- Peak VRAM.
- Disk consumption.
- Actual daily throughput.

Report whether the hardware supports the target production volume.

---

## 38. IMPLEMENTATION ORDER

Do not implement everything randomly or concentrate on cosmetic improvements first.

Use this sequence:

### Phase 0

Repository audit, branch reconciliation, baseline tests and dependency verification.

### Phase 1

Critical correctness fixes:

- Evidence verification.
- Numerical handling.
- Source URLs.
- Topic revisions.
- Pair status.
- Transaction safety.
- Storage protection.

### Phase 2

Evidence-first research and editorial intelligence.

### Phase 3

Script improvements and complete evidence-backed visual planning.

### Phase 4

Narration, subtitles, rendering, thumbnails and metadata.

### Phase 5

Persistent task queue, retries, recovery, scheduling and reserve management.

### Phase 6

Complete quality assurance and compliance.

### Phase 7

Professional Angular frontend integration.

### Phase 8

Official authorized publishing and manual fallbacks.

### Phase 9

Analytics, growth optimization and monetization.

### Phase 10

Documentation, integration tests, performance benchmarking and final acceptance.

After each phase:

1. Run relevant tests.
2. Fix failures.
3. Update documentation.
4. Update persistent progress.
5. Record remaining limitations.
6. Continue to the next feasible phase.

---

## 39. CONTEXT AND SESSION MANAGEMENT

This project may exceed one Claude Code context window.

Maintain durable progress inside the repository.

Update `docs/PROGRESS_5WKNOW.md` after each verified milestone.

Maintain `docs/IMPLEMENTATION_CHECKLIST.md` as the authoritative requirement checklist.

Include:

- Current phase.
- Completed features.
- Modified files.
- Test commands.
- Actual test results.
- Known bugs.
- Remaining work.
- Blockers.
- Next concrete implementation task.

Do not repeatedly re-audit completed work without a reason.

When resuming in a new session, read the persistent progress files and continue from the next unfinished task.

Do not paste the entire topic calendar into the model context.

Load only relevant date ranges and configuration.

Do not stop after creating a plan.

Do not ask for routine confirmation for safe, reversible local implementation.

Request explicit authorization for external account access, actual uploads, spending, destructive operations or pushing changes.

If blocked on external credentials, platform approval or hardware, continue with unrelated feasible implementation and mocked tests.

Clearly distinguish mocked integration tests from real authorized operation.

---

## 40. FUTURE SaaS-READY ARCHITECTURE

The immediate objective is a single-user local application.

Design the software cleanly enough to support future commercialization.

Potential future features:

- Multiple brands.
- Multiple channels.
- Multiple languages.
- Multiple content calendars.
- Multiple visual identities.
- Multiple narration profiles.
- User accounts.
- Workspaces.
- Tenant isolation.
- Cloud deployment.

Do not implement expensive cloud infrastructure now.

Avoid premature complexity.

Keep brand-specific rules configurable so that a future general-purpose product is possible.

---

## 41. FINAL DEFINITION OF DONE

The project is complete only when the implemented and tested functionality supports the intended workflow, with any unavoidable external restrictions clearly identified.

The final system must allow the owner to open 5WKnow Studio and manage:

- Daily questions.
- Research.
- Verified facts.
- Scripts.
- Animated scenes.
- Narration.
- Captions.
- Video production.
- Thumbnails.
- SEO.
- Quality control.
- Scheduling.
- Authorized publishing or compliant manual exports.
- Analytics.
- Growth optimization.
- Monetization.
- System resources.

The desired operational workflow is:

1. Start the local application.
2. Select or configure operating mode.
3. Review the editorial calendar.
4. Prepare the five daily topics.
5. Automatically research and verify facts.
6. Generate independent short and long scripts.
7. Generate original animated visual compositions.
8. Generate narration and subtitles.
9. Render ten unique video masters.
10. Generate thumbnails and metadata.
11. Perform mandatory QA.
12. Queue compliant authorized publication.
13. Export videos for manual publication where direct publishing is blocked.
14. Collect available analytics.
15. Improve future editorial decisions.
16. Maintain production records and the content reserve.
17. Repeat according to the configured schedule.

The ultimate target remains:

**Five questions. Ten original video masters. Fifteen potential platform uploads per day. Zero additional mandatory paid-service costs.**

Never sacrifice factual accuracy, originality, copyright compliance, platform compliance or educational value to meet this target.

---

## 42. START IMPLEMENTATION NOW

Begin by inspecting the repository, current branch, uncommitted changes and both implementation branches.

Read the master requirements and progress documents.

Reconcile the latest implementation state.

Run the baseline tests.

Create a detailed persistent implementation checklist.

Then immediately start implementing the highest-priority unresolved requirements.

Do not return only an architectural proposal.

Continue implementing, integrating, testing and correcting the application through the available development session.

At each checkpoint, report actual completed work and remaining blockers.

Do not claim that the entire project is finished until the relevant acceptance tests have passed.

Build a real, maintainable, professional 5WKnow Studio application.
