"""Configuration: built-in defaults < config/default.yaml < config/local.yaml < env vars.

Environment overrides use ``FACELESS__SECTION__KEY=value`` (double underscores),
e.g. ``FACELESS__RENDER__ENCODER=libx264``. ``VIDEO_ENCODER`` and ``OLLAMA_HOST``
are honoured for compatibility with the dev container.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PathsConfig(_Section):
    # Relative paths resolve against the project root.
    data_dir: str = "data"
    content_dir: str = "content"
    fonts_dir: str = "/usr/share/fonts/truetype/dejavu"


class ChannelConfig(_Section):
    name: str = "5WKnow"
    language: str = "en"
    default_hashtags: list[str] = Field(default_factory=lambda: ["#5WKnow", "#facts"])
    # Variety between videos (YouTube does not monetize "mass-produced, repetitive" content):
    # each new video gets a different look (transitions, caption colour); see compliance.py
    vary_looks: bool = True
    # Narrator voices to rotate between new videos (empty = always tts.voice)
    rotate_voices: list[str] = Field(default_factory=list)


class ScriptConfig(_Section):
    # Shorts aim for 80 s: 170-190 words ≈ 75-84 s estimated with scene pauses
    target_words_min: int = 170
    target_words_max: int = 190
    hard_words_min: int = 80
    hard_words_max: int = 220
    # Kokoro af_heart measured 2.16-2.59 words/s (2.45 on the 1 Dec 2026 test Short)
    words_per_second: float = 2.4
    max_estimated_s: float = 86.0  # scripts estimated longer than this cannot be approved
    min_estimated_s: float = 62.0  # Shorts must end up strictly over 60 s
    min_scenes: int = 4
    max_scenes: int = 12


class LLMConfig(_Section):
    provider: Literal["ollama", "manual"] = "ollama"
    host: str = "http://ollama:11434"
    model: str = "qwen3:4b"
    num_ctx: int = 6144
    reduced_num_ctx: int = 2048
    temperature: float = 0.6
    timeout_s: float = 600.0
    max_attempts: int = 3
    keep_alive: str | int = 0
    estimated_vram_mib: int = 3800


class TTSConfig(_Section):
    provider: Literal["kokoro", "espeak", "user"] = "kokoro"
    kokoro_repo: str = "hexgrad/Kokoro-82M"
    voice: str = "af_heart"
    lang_code: str = "a"
    speed: float = 1.0
    sample_rate: int = 24000
    pause_between_scenes_ms: int = 250  # scenes are short beats (often one sentence)
    tail_silence_ms: int = 700
    narration_lufs: float = -16.0
    device: Literal["cpu", "cuda"] = "cpu"


class SubtitleConfig(_Section):
    model: str = "small.en"
    fallback_model: str = "base.en"
    device: Literal["cpu", "cuda"] = "cpu"
    compute_type: str = "int8"
    # "words": Shorts-style, 1-3 big words at a time with the spoken word highlighted;
    # "lines": classic two-line subtitles.
    style: Literal["words", "lines"] = "words"
    min_words: int = 1
    max_words: int = 3
    max_chars_per_line: int = 15
    max_lines: int = 2
    min_duration_s: float = 0.3
    font: str = "DejaVu Sans"
    font_size: int = 90
    outline: int = 6
    shadow: int = 2
    primary_colour: str = "&H00FFFFFF"
    accent_colour: str = "&H0000D7FF"
    outline_colour: str = "&H00000000"
    highlight_keywords: bool = False
    # captions at the bottom, just above the platforms' own buttons and description text
    # (animated content stays above them: video/src/scenes.tsx useBox)
    margin_v: int = 420
    margin_l: int = 90
    margin_r: int = 170  # right-side action buttons
    divergence_ratio_warn: float = 0.9
    # Language of the burned-in captions. "en" = the narration itself; anything else is a
    # sentence-by-sentence translation by the local LLM, timed to the English narration.
    burn_language: str = "en"  # default for new videos; "none" = no burned-in subtitles
    translate_model: str = ""  # empty = llm.model


class RenderConfig(_Section):
    # "remotion": smooth motion, transitions and animated captions (video/ project);
    # "ffmpeg": the original renderer. If Remotion cannot run, FFmpeg is used and the
    # reason is recorded in the render details.
    engine: Literal["remotion", "ffmpeg"] = "remotion"
    transitions: list[Literal["none", "fade", "slide", "zoom", "whip"]] = Field(
        default_factory=lambda: ["whip", "zoom", "slide", "fade"])  # cycled between scenes
    transition_s: float = 0.33
    remotion_crf: int = 17
    remotion_concurrency: int = 2  # most Chrome tabs rendering in parallel (RAM ~0.5 GB each)
    # Pictures are never enlarged more than this (zoom depth adapts; photo search skips
    # smaller pictures)
    max_upscale: float = 1.3
    width: int = 1080
    height: int = 1920
    fps: int = 30
    preview_width: int = 540
    preview_height: int = 960
    encoder: Literal["auto", "h264_nvenc", "libx264"] = "auto"
    x264_crf: int = 18
    x264_preset: str = "medium"
    nvenc_cq: int = 19
    nvenc_preset: str = "p5"
    audio_bitrate: str = "192k"
    audio_rate: int = 48000
    loudness_lufs: float = -14.0
    true_peak_db: float = -1.0
    music_volume_db: float = -22.0
    overlay_on_media: bool = False  # draw the scene's overlay text on photos (off by request)
    # Channel logo in a top corner of every video ("" = none; relative to the project).
    # 200 px from the top keeps it below the TikTok/Shorts top bar and clear of the
    # buttons on the right, the captions and the centred "#5" badge.
    watermark: str = "content/brand/5wknow-watermark.png"
    watermark_corner: Literal["top-left", "top-right"] = "top-left"
    watermark_width: int = 150  # px at 1080 wide (scaled for previews)
    watermark_top: int = 200
    watermark_margin: int = 40
    watermark_opacity: float = Field(0.9, ge=0, le=1)
    max_speedup: float = 1.08  # narration may be sped up this much to fit the length gate
    motion_zoom: float = 0.10
    # Still scenes longer than this cut halfway to a close-up of the same picture, so the
    # picture changes every few seconds (0 = off).
    punch_in_min_s: float = 4.0
    fit_mode: Literal["auto", "crop", "pad"] = "auto"
    duration_tolerance_s: float = 0.15
    scene_timeout_s: float = 600.0
    final_timeout_s: float = 1800.0


class ResourceConfig(_Section):
    vram_headroom_mib: int = 768
    ram_headroom_mib: int = 3072
    gpu_lock_timeout_s: float = 900.0
    nvenc_vram_mib: int = 300
    sample_interval_s: float = 1.0


class ResearchConfig(_Section):
    # Name fragments used to find the research column in the calendar.
    calendar_column_hints: list[str] = Field(default_factory=lambda: ["research", "source"])
    # With no research in the calendar, look the topic up on English Wikipedia (free API)
    # as a starting source. Its claims stay flagged for your fact-check.
    auto_wikipedia: bool = True
    max_sources: int = 4
    excerpt_chars: int = 1500
    # Evidence gate (5WKnow): fetch up to this many second sources from the reputable
    # references the Wikipedia articles cite (robots.txt respected; 0 = off), and require
    # this many independent sites per claim.
    second_sources: int = 5
    # One web search per topic (websearch.py): how many of the first results are read; 0 = off
    web_results: int = Field(3, ge=0, le=5)
    min_independent_sites: int = 2
    full_text_evidence: bool = True  # check claims against each source's full text


class VisualsConfig(_Section):
    # Where scene pictures come from, in order. No generated graphics: if every source
    # fails for a scene, the assets step stops and asks you to pick or upload a photo.
    # "sources" = free photos shown in the job's Wikipedia source articles.
    # "pexels" moves first for scenes that name nothing specific (a cash register, a
    # shopping cart); named things (IKEA, Black Friday) keep sources/Commons first.
    order: list[str] = Field(default_factory=lambda: ["library", "sources", "commons",
                                                      "pexels", "openverse", "comfyui"])
    commons_licenses: list[str] = Field(default_factory=lambda: [
        "public domain", "pd", "cc0", "cc by 1.0", "cc by 2.0", "cc by 2.5", "cc by 3.0",
        "cc by 4.0", "cc-by-1.0", "cc-by-2.0", "cc-by-2.5", "cc-by-3.0", "cc-by-4.0"])
    commons_min_width: int = 1200  # sharp at 1080x1920 after the close-up zoom
    commons_candidates: int = 12
    # No recognisable people in the foreground: pictures where a face would be at least this
    # many pixels tall in the video (at the deepest close-up) are skipped (0 = off)
    max_face_px: int = 110
    # ...and pictures where a person (any view: profile, masked, from behind) would fill at
    # least this share of the screen height in the close-up (0 = off)
    max_person_frac: float = 0.5


class StockConfig(_Section):
    # Pexels stock videos/photos; used only when PEXELS_API_KEY is set (in .env)
    pexels_enabled: bool = True
    max_download_mb: int = 80
    timeout_s: float = 30.0
    per_scene_candidates: int = 3
    search_results: int = 40  # results looked at per search term
    orientation: Literal["portrait", "landscape"] = "portrait"  # long videos: landscape


class ComfyConfig(_Section):
    enabled: bool = True
    use_by_default: bool = True  # every scene gets an AI image unless a library clip matches
    host: str = "http://comfyui:8188"  # compose service name, seen from the dev container
    # SDXL base 1.0 (sd15_portrait.json + v1-5-pruned-emaonly.safetensors, 512x768, is the
    # lighter alternative)
    workflow: str = "config/comfyui/sdxl_portrait.json"
    checkpoint: str = "sd_xl_base_1.0.safetensors"
    checkpoint_license: str = "CreativeML Open RAIL++-M (stable-diffusion-xl-base-1.0)"
    checkpoint_commercial_use: bool = True  # Open RAIL++-M allows commercial use of outputs
    style: str = ("professional documentary photograph, natural light, photorealistic, "
                  "35mm lens, sharp focus, highly detailed, depth of field")
    width: int = 768  # SDXL's native ~9:16 size
    height: int = 1344
    steps: int = 30
    reduced_steps: int = 20
    cfg: float = 6.0
    timeout_s: float = 300.0
    estimated_vram_mib: int = 5200  # SDXL fp16 with ComfyUI's low-VRAM offloading


class CacheConfig(_Section):
    max_gb: float = 10.0


class LongConfig(_Section):
    """Horizontal long videos for YouTube (16:9 deep dives on one topic). A job made as a
    long video uses these values instead of the Shorts ones (see Settings.for_shape)."""
    width: int = 1920
    height: int = 1080
    preview_width: int = 960
    preview_height: int = 540
    # Kokoro speaks ~2.2 words/s plus scene pauses: 900-1200 words ≈ 7-9.5 minutes
    target_words_min: int = 900
    target_words_max: int = 1200
    hard_words_min: int = 750
    hard_words_max: int = 1350
    min_estimated_s: float = 360.0
    max_estimated_s: float = 590.0
    # Long videos made for a topic from now on (0 = the limits above); stored with each
    # video, so finished ones keep the limits they were made with
    new_min_s: float = 0.0
    new_words_min: int = 1200
    new_words_max: int = 1320
    min_scenes: int = 25
    max_scenes: int = 70
    paragraphs: str = "10 to 14"  # asked of the script writer
    # Narration per picture: 20-40 words (8-15 s; close-ups change the shot every few s)
    beat_min_words: int = 20
    beat_max_words: int = 40
    num_ctx: int = 8192  # the longer narration and storyboard need more context
    excerpt_chars: int = 2500  # of each source shown to the script writer (Shorts: 800)
    # Classic subtitles at the bottom (no platform buttons cover a 16:9 video)
    caption_font_size: int = 64
    caption_max_words: int = 5
    caption_max_chars_per_line: int = 32
    caption_margin_v: int = 80
    caption_margin_l: int = 160
    caption_margin_r: int = 160
    watermark_corner: Literal["top-left", "top-right"] = "top-right"
    watermark_width: int = 170
    watermark_top: int = 40
    ai_image_width: int = 1344  # SDXL's native ~16:9 size
    ai_image_height: int = 768


class DurationGate(_Section):
    """Final video length rule, measured on the rendered file (seconds)."""
    min_s: float
    target_s: float
    max_s: float
    inclusive: bool  # Shorts: 60 < d < 90 (exclusive); long videos: 360 <= d <= 600

    def ok(self, seconds: float) -> bool:
        if self.inclusive:
            return self.min_s <= seconds <= self.max_s
        return self.min_s < seconds < self.max_s

    def describe(self) -> str:
        lo, hi = ("≥", "≤") if self.inclusive else (">", "<")
        return f"{lo} {self.min_s:g} s and {hi} {self.max_s:g} s"


class FiveWConfig(_Section):
    """5WKnow production rules (docs/MIGRATION_PLAN.md). Checked at startup: the system
    never uses paid services, and real publishing stays off until the owner enables it."""
    brand: str = "5WKnow"
    slogan: str = "Five Questions. Five Answers. Every Day."
    # Spoken and shown at the end of every new video ("" = no closing line). Each video keeps
    # the line it was made with. ``spoken_brand`` is how the narrator says the brand.
    follow_line: str = Field("Follow 5WKnow for five new answers every day.", max_length=90)
    spoken_brand: str = "Five W Know"
    # Narrator of each series (a voice chosen for one video wins)
    voices: dict[str, str] = Field(default_factory=lambda: {
        "WHO": "bm_george", "WHAT": "af_heart", "WHERE": "bf_emma", "WHEN": "am_michael",
        "WHY": "am_fenrir"})
    # Official accounts: each platform's text links to the other ("" = no link)
    tiktok_url: str = "https://www.tiktok.com/@5wknow"
    youtube_url: str = "https://www.youtube.com/channel/UCTGh2B4agMbzSHFVEhKjk2w"
    language: str = "en"
    timezone: str = "Europe/Rome"
    categories: list[str] = Field(default_factory=lambda: ["WHO", "WHAT", "WHERE", "WHEN",
                                                           "WHY"])
    questions_per_day: int = 5
    topics_file: str = "5wknow-master/topics.json"
    short: DurationGate = Field(default_factory=lambda: DurationGate(
        min_s=60, target_s=80, max_s=90, inclusive=False))
    long: DurationGate = Field(default_factory=lambda: DurationGate(
        min_s=360, target_s=480, max_s=600, inclusive=True))
    reuse_short_master: bool = True  # one vertical file for TikTok and YouTube Shorts
    max_retries: int = Field(3, ge=0, le=10)
    paid_services_allowed: bool = False
    paid_apis_allowed: bool = False
    paid_assets_allowed: bool = False
    monthly_api_budget: float = 0.0
    publish_enabled: bool = False  # only the owner turns this on, after successful tests
    reserve_days: int = 7
    # Default publishing times (local, Europe/Rome); long video one hour after its short
    schedule: dict[str, str] = Field(default_factory=lambda: {
        "WHO": "09:00", "WHAT": "12:00", "WHERE": "15:00", "WHEN": "18:00", "WHY": "21:00"})
    long_offset_minutes: int = 60

    @field_validator("paid_services_allowed", "paid_apis_allowed", "paid_assets_allowed")
    @classmethod
    def _no_paid(cls, v: bool) -> bool:
        if v:
            raise ValueError("5WKnow runs at zero additional cost: paid services, APIs and "
                             "assets cannot be enabled")
        return v

    @field_validator("monthly_api_budget")
    @classmethod
    def _no_budget(cls, v: float) -> float:
        if v != 0:
            raise ValueError("monthly_api_budget must be 0 (no paid APIs)")
        return v

    @field_validator("categories")
    @classmethod
    def _five_ws(cls, v: list[str]) -> list[str]:
        if v != ["WHO", "WHAT", "WHERE", "WHEN", "WHY"]:
            raise ValueError("categories must be WHO, WHAT, WHERE, WHEN, WHY in this order")
        return v

    @field_validator("schedule")
    @classmethod
    def _times(cls, v: dict[str, str]) -> dict[str, str]:
        import re as _re
        for k, t in v.items():
            if k not in ("WHO", "WHAT", "WHERE", "WHEN", "WHY") or \
                    not _re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t):
                raise ValueError(f"schedule {k}={t!r}: use a category and HH:MM")
        return v


class StudioConfig(_Section):
    """5WKnow Studio operation (master prompt V2 §20-24). Safe defaults: approval mode,
    live publishing off, never backfill missed days automatically."""
    mode: Literal["manual", "approval", "autopilot"] = "approval"
    # One click: every step runs by itself and the owner only confirms the finished video
    one_click: bool = True
    # storage guard: never start work that would leave less than this free
    min_free_gb: float = Field(2.0, ge=0.5)
    short_job_gb: float = Field(0.4, gt=0)  # peak space of one Short (render work incl.)
    long_job_gb: float = Field(1.2, gt=0)   # peak space of one long video
    source_cache_days: int = Field(30, ge=1)  # cached source texts older than this refresh
    keep_thumbnail_versions: int = Field(3, ge=1)
    # persistent task queue
    task_max_attempts: int = Field(3, ge=1, le=10)
    task_backoff_s: float = Field(60.0, ge=1)  # doubled after every failed attempt
    task_lease_s: float = Field(900.0, ge=30)  # a worker silent this long lost its task
    worker_poll_s: float = Field(5.0, gt=0)
    # scheduling: the long video goes out first, its Short this many minutes later
    short_after_long_minutes: int = Field(45, ge=0, le=720)
    rotate_slots: bool = False  # experiment: rotate categories between the five slots
    production_start: str = ""  # first date to produce ("" = today); never backfilled
    backfill_missed: bool = False  # True only if the owner wants missed days made later
    reserve_days: int = Field(7, ge=0, le=30)
    hashtags_max: int = Field(5, ge=1, le=10)


class Settings(_Section):
    project_root: Path = Path(".")
    paths: PathsConfig = Field(default_factory=PathsConfig)
    channel: ChannelConfig = Field(default_factory=ChannelConfig)
    script: ScriptConfig = Field(default_factory=ScriptConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    subtitles: SubtitleConfig = Field(default_factory=SubtitleConfig)
    render: RenderConfig = Field(default_factory=RenderConfig)
    resources: ResourceConfig = Field(default_factory=ResourceConfig)
    research: ResearchConfig = Field(default_factory=ResearchConfig)
    visuals: VisualsConfig = Field(default_factory=VisualsConfig)
    reviewer: str = ""  # your name, recorded with approvals (set it in the dashboard)
    stock: StockConfig = Field(default_factory=StockConfig)
    comfyui: ComfyConfig = Field(default_factory=ComfyConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    long: LongConfig = Field(default_factory=LongConfig)
    fivew: FiveWConfig = Field(default_factory=FiveWConfig)
    studio: StudioConfig = Field(default_factory=StudioConfig)

    def duration_gate(self) -> DurationGate:
        """The final-length rule for these settings (long videos: inclusive 360-600 s;
        Shorts: exclusive 60-90 s)."""
        return self.fivew.long if self.render.width > self.render.height else self.fivew.short

    def for_shape(self, shape: str) -> Settings:
        """Settings for a job's shape: "short" (vertical, these settings) or "long"
        (horizontal YouTube video: a copy with the ``long`` values applied)."""
        if shape != "long":
            return self
        L, s = self.long, self.model_copy(deep=True)
        r, sc, sub = s.render, s.script, s.subtitles
        r.width, r.height = L.width, L.height
        r.preview_width, r.preview_height = L.preview_width, L.preview_height
        r.watermark_corner, r.watermark_width = L.watermark_corner, L.watermark_width
        r.watermark_top = L.watermark_top
        sc.target_words_min, sc.target_words_max = L.target_words_min, L.target_words_max
        sc.hard_words_min, sc.hard_words_max = L.hard_words_min, L.hard_words_max
        sc.min_estimated_s, sc.max_estimated_s = L.min_estimated_s, L.max_estimated_s
        sc.min_scenes, sc.max_scenes = L.min_scenes, L.max_scenes
        sub.font_size, sub.max_words = L.caption_font_size, L.caption_max_words
        sub.max_chars_per_line = L.caption_max_chars_per_line
        sub.margin_v, sub.margin_l, sub.margin_r = (L.caption_margin_v, L.caption_margin_l,
                                                     L.caption_margin_r)
        s.llm.num_ctx = max(s.llm.num_ctx, L.num_ctx)
        s.stock.orientation = "landscape"
        s.comfyui.width, s.comfyui.height = L.ai_image_width, L.ai_image_height
        return s

    @field_validator("project_root")
    @classmethod
    def _abs_root(cls, v: Path) -> Path:
        return v.resolve()

    def resolve(self, p: str | Path) -> Path:
        path = Path(p).expanduser()
        return path if path.is_absolute() else (self.project_root / path).resolve()

    @property
    def data_dir(self) -> Path:
        return self.resolve(self.paths.data_dir)

    @property
    def content_dir(self) -> Path:
        return self.resolve(self.paths.content_dir)

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def library_dir(self) -> Path:
        return self.data_dir / "library"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "db" / "faceless.sqlite3"

    @property
    def locks_dir(self) -> Path:
        return self.data_dir / "locks"

    def font_file(self, bold: bool = True) -> Path:
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        return self.resolve(self.paths.fonts_dir) / name

    def watermark_file(self) -> Path | None:
        """The channel logo for videos, or None when turned off or the file is missing."""
        if not self.render.watermark:
            return None
        p = self.resolve(self.render.watermark)
        return p if p.is_file() else None


def find_project_root(start: Path | None = None) -> Path:
    env = os.environ.get("FACELESS_HOME")
    if env:
        return Path(env).resolve()
    here = (start or Path.cwd()).resolve()
    for cand in [here, *here.parents]:
        if (cand / "config" / "default.yaml").is_file():
            return cand
    # Fallback: repository layout backend/src/faceless_studio/config.py
    return Path(__file__).resolve().parents[3]


def _deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _env_overrides(environ: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in environ.items():
        if not key.startswith("FACELESS__"):
            continue
        parts = [p.lower() for p in key[len("FACELESS__") :].split("__") if p]
        if len(parts) < 2:
            continue
        node = out
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = yaml.safe_load(value) if value else value
    if environ.get("VIDEO_ENCODER"):
        out.setdefault("render", {}).setdefault("encoder", environ["VIDEO_ENCODER"])
    if environ.get("OLLAMA_HOST"):
        out.setdefault("llm", {}).setdefault("host", environ["OLLAMA_HOST"])
    if environ.get("APP_DATA_DIR"):
        out.setdefault("paths", {}).setdefault("data_dir", environ["APP_DATA_DIR"])
    return out


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top level must be a mapping")
    return data


def load_dotenv(path: Path) -> None:
    """KEY=VALUE lines from .env into the environment (variables already set win).
    Values are never logged or printed."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.removeprefix("export ").split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key.isidentifier() and key not in os.environ:
            os.environ[key] = value


def load_settings(
    root: Path | None = None,
    extra_file: Path | None = None,
    environ: dict[str, str] | None = None,
) -> Settings:
    root = (root or find_project_root()).resolve()
    if environ is None:
        load_dotenv(root / ".env")
    merged: dict[str, Any] = {}
    for f in [root / "config" / "default.yaml", root / "config" / "local.yaml", extra_file]:
        if f is not None:
            merged = _deep_merge(merged, _read_yaml(Path(f)))
    merged = _deep_merge(merged, _env_overrides(dict(os.environ if environ is None else environ)))
    merged["project_root"] = root
    return Settings.model_validate(merged)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
