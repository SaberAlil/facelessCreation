# Dependency, model and media licenses

Checked on 26 Nov 2026 from installed package metadata, Hugging Face model cards and
`ollama show`. Re-check before commercial use; licenses can change between versions.
This is engineering documentation, not legal advice.

## Models (downloaded locally, never redistributed by this project)

| Model | Used for | License | Commercial use | Notes |
|---|---|---|---|---|
| `hexgrad/Kokoro-82M` (rev `f3ff357179`), voices `af_heart` (default), `af_bella`, `af_nicole`, `am_michael`, `am_fenrir`, `am_puck`, `bf_emma`, `bm_george`, `bm_fable` | narration | Apache-2.0 | yes | Weights and voice packs are in the same Apache-2.0 repo. Voices other than `af_heart` (~0.5 MB each) download on first use from the same revision. |
| `Systran/faster-whisper-small.en` (rev `d1d751a5f8`) | caption timing | MIT | yes | Conversion of OpenAI Whisper (MIT). `base.en` fallback is also MIT. |
| `qwen3:4b` via Ollama (Q4_K_M) | optional script drafts | Apache-2.0 | yes | Drafts are flagged for human fact-checking; the model is not a source. |
| OpenCV Zoo YuNet `face_detection_yunet_2023mar.onnx` (232 KB, sha256 `8f2383e4…2fa4`) | face check: no recognisable people in the foreground | MIT | yes | Downloaded 29 Nov 2026 into `models/face/` (re-downloaded and checksum-verified if missing). |
| OpenCV Zoo NanoDet-Plus `object_detection_nanodet_2022nov.onnx` (3.8 MB, sha256 `4b82da99…0186`) | person check: nobody large in the foreground (any view) | Apache-2.0 | yes | Downloaded 29 Nov 2026 into `models/person/` (re-downloaded and checksum-verified if missing). |
| spaCy `en_core_web_sm` 3.8.0 | Kokoro text processing (misaki) | MIT | yes | **Installed automatically by misaki on first Kokoro run** (12.8 MB pip download). |
| `stabilityai/stable-diffusion-xl-base-1.0` → `sd_xl_base_1.0.safetensors` (6.94 GB, sha256 `31e35c80…7f5b`, repo rev `4621659840`) | AI images via ComfyUI (default since 29 Nov 2026) | CreativeML Open RAIL++-M | yes, with use restrictions | Downloaded 29 Nov 2026 with approval into `models/comfyui/checkpoints/`. Same use restrictions as below (no deceptive, defamatory or harmful uses, no impersonation); outputs are labelled AI-generated. |
| `stable-diffusion-v1-5/stable-diffusion-v1-5` → `v1-5-pruned-emaonly.safetensors` (4.27 GB, sha256 `6ce01616…fa2fa`, repo rev `451f4fe161`) | AI images via ComfyUI | CreativeML OpenRAIL-M | yes, with use restrictions | Downloaded 26 Nov 2026 with approval into `models/comfyui/checkpoints/`. The license forbids e.g. deceptive, defamatory or harmful uses and impersonation; outputs are AI-generated and are labelled as such in the export. |

## Photos in videos

| Source | Accepted licences | Credits |
|---|---|---|
| Photos in your Wikipedia sources | Only files hosted on Wikimedia Commons, with the same licence rule as the row below; files uploaded only to Wikipedia (often non-free) are skipped. Photos from other websites are never used. | Same as Commons. |
| Wikimedia Commons (search API) | Public domain, CC0, CC BY (any version). **Not** CC BY-SA, NC, ND or GFDL: share-alike could require licensing the whole video the same way. | Photographer + licence recorded per scene; CC BY credits are added to the YouTube/TikTok/Instagram texts automatically. |
| Openverse (api.openverse.org, anonymous) | Same rule: CC0, public domain mark, CC BY only (requested from the API and checked again). Photos come from Flickr, StockSnap, Commons and others. | Creator + licence + source page recorded; CC BY credits exported. Openverse's licence data comes from the source sites: check the source page for anything you publish widely. |
| Your uploads | You confirm you own them or may use them commercially. | — |
| **People in photos** | A Creative Commons licence covers only the photographer's copyright, not the consent of the people shown (image/personality rights; in Italy Civil Code art. 10 and copyright law art. 96-97). Photos with a recognisable person in the foreground (face check) or Commons' "personality rights" warning are never picked automatically; your uploads get a warning. | — |
| AI images (Stable Diffusion 1.5) | CreativeML OpenRAIL-M | Marked as AI-generated in the export. |

## Research data

| Source | License | How it is used |
|---|---|---|
| English Wikipedia (API, only when the calendar's research cell is empty) | CC BY-SA 4.0 text | Short excerpts are passed to the local LLM as background; they are not reproduced in videos. Claims built on them stay flagged until you check them. |
| Web search results (DuckDuckGo HTML, one request per topic) and the pages found | the publishers' terms | Read only where robots.txt allows; short excerpts go to the local LLM, are not reproduced, and the source is listed in the description. |
| Pages you list in the calendar | the publisher's terms | Fetched once (public pages only, bounded size) to give the LLM relevant paragraphs. |

## Drawings and sounds

| Item | License | Notes |
|---|---|---|
| Microsoft Fluent Emoji (flat), 242 drawings in `video/src/emoji.json` | MIT | Copyright Microsoft Corporation. Taken from `@iconify-json/fluent-emoji-flat` 1.2.6 (3 Dec 2026) with `backend/scripts/fluent_icons.py`; only element ids were changed. |
| Sound effects | none needed | Synthesised by `sfx.py` (no recordings). |
| github.com/itsPremkumar/Automated-Video-Generator (MIT), github.com/outscal/video-generator (no licence) | not used | Ideas only: no code, prompts or assets were copied from either. |

## Programs invoked as separate processes

| Program | License | Notes |
|---|---|---|
| FFmpeg 5.1 (Debian build, `--enable-gpl`, libx264, libass) | GPL-2.0+ | Used as an external tool; not linked into this project. |
| NVENC (NVIDIA driver) | NVIDIA driver license | Loaded by FFmpeg from the host driver at runtime. |
| espeak-ng 1.51 | GPL-3.0+ | Demo TTS only (`--provider espeak`), output is marked demo and cannot be approved. |
| Ollama | MIT | Separate container. |
| ComfyUI (optional) | GPL-3.0 | Separate container, local API only. |
| Remotion 4.0.544 (`video/`, renders the picture track) | Remotion License | **Free for individuals, for-profit companies with up to 3 employees, and non-profits; larger companies need a paid Company License** (remotion.dev/license). Checked 29 Nov 2026 in `video/node_modules/remotion/LICENSE.md`. Set `render.engine: ffmpeg` to render without it. |
| d3-geo 3.1.1, topojson-client 3.1.0 (`video/`, map projection and TopoJSON decoding) | ISC | Bundled with the renderer; no network at render time. |
| world-atlas 2.0.2 (`video/`) — Natural Earth 1:110m country shapes | ISC package; Natural Earth data is public domain | Used by the WorldMap / MapZoom scenes (Natural Earth I projection); country names copied to `backend/src/faceless_studio/data/countries.json`. Maps show disputed borders as Natural Earth draws them. |
| Chrome Headless Shell (downloaded by Remotion) | BSD-3-Clause (Chromium) + third-party notices | Used locally by Remotion to draw frames. |

## Python packages (main ones)

| Package | Version | License |
|---|---|---|
| kokoro | 0.9.4 | Apache-2.0 |
| misaki | 0.9.4 | Apache-2.0 |
| espeakng-loader | 0.2.4 | bundles espeak-ng (GPL-3.0) as misaki's fallback phonemizer |
| phonemizer-fork | 3.3.2 | GPL-3.0+ |
| num2words | 0.5.14 | LGPL |
| torch (CPU) | 2.15.0 | BSD-3-Clause (+ bundled third-party licenses) |
| faster-whisper | 1.2.1 | MIT |
| ctranslate2 | 4.9.1 | MIT |
| spacy | 3.8.18 | MIT |
| transformers | 5.24.1 | Apache-2.0 |
| huggingface-hub | 2.4.0 | Apache-2.0 |
| onnxruntime | 1.32.0 | MIT |
| opencv-python-headless | 5.1.0.95 | Apache-2.0 (+ bundled third-party licences) |
| numpy | 2.4.6 | BSD-3-Clause and others |
| soundfile | 0.14.0 | BSD-3-Clause |
| fastapi | 0.165.0 | MIT |
| uvicorn | 0.54.0 | BSD-3-Clause |
| typer / rich | 0.29.3 / 15.0.0 | MIT |
| pydantic | 2.14.4 | MIT |
| httpx | 0.28.1 | BSD-3-Clause |
| openpyxl | 3.1.5 | MIT |
| PyYAML | 6.0.4 | MIT |

The GPL/LGPL components are used privately on this machine. If you ever **distribute**
this software (not just its videos), review those obligations first. Videos you
render are not derivative works of these tools.

## Frontend

Angular 22 (MIT), RxJS (Apache-2.0), TypeScript (Apache-2.0), Vitest (MIT). Full list:
`cd frontend && npx license-checker --summary` (not installed by default).

## Media in rendered videos

| Source | License recorded in the job's `sources.json` |
|---|---|
| Original procedural graphics | Original work generated by Faceless Studio (owned by the channel) |
| 5WKnow logo and watermark (`content/brand/`) | Original work made for the channel on 30 Nov 2026 (Montserrat, SIL OFL 1.1, embedded in the SVGs) |
| Font: DejaVu Sans Bold (`fonts-dejavu-core` 2.37) | Bitstream Vera license + public domain changes: free, commercial use allowed |
| Captions font: Montserrat ExtraBold (`@fontsource/montserrat` 5.3.0, Remotion renderer) | SIL Open Font License 1.1: free, commercial use allowed |
| Library media you import | Whatever you record with `faceless library add --license …` (required) |
| Pexels videos and photos (used when `PEXELS_API_KEY` is set) | Pexels License (free for commercial use, attribution appreciated not required; no selling unaltered copies, no implying endorsement by people shown). Creator and page recorded; credits exported. |
| Background music (optional) | Only tracks you import with a commercial, cross-platform license |

No third-party stock footage or music was used in the test videos produced so far.
