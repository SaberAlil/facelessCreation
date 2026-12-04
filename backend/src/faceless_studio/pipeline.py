"""Stage orchestration, freshness (content hashes), derived job state and review gates.

State is *derived* from artifacts and approvals: every approval stores the hash of what
was approved and only counts while that hash still matches. Editing or regenerating an
upstream artifact therefore invalidates downstream approvals and marks derived stages
stale, without any bookkeeping that could drift.
"""

from __future__ import annotations

import contextvars
import functools
import inspect
import logging
import re
import shutil
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from . import assets as assets_mod
from . import prepared, quality, render, research, subtitles, voice
from .config import Settings
from .jobs import Studio, files_hash
from .resources import GpuOutOfMemory, StageMetrics, StageMonitor, file_lock
from .schemas import (
    STATE_ORDER,
    AssetManifest,
    CaptionTrack,
    JobState,
    Research,
    Script,
    VoiceTiming,
    Word,
)
from .util import (
    FacelessError,
    GateError,
    NotFoundError,
    ValidationFailed,
    atomic_write_text,
    hash_obj,
    read_json,
    sha256_file,
    user_file,
    utcnow,
    write_json,
)

log = logging.getLogger("faceless")

STAGES = ["script", "voice", "assets", "subtitles", "render", "export"]


@dataclass
class Gate:
    """Where automatic progress stops, and what a human must do next."""

    job_id: str
    state: JobState
    reason: str
    next_command: str
    done: bool = False


@dataclass
class StageOutcome:
    stage: str
    details: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    fallbacks: list[str] = field(default_factory=list)


LANGUAGES = {"en": "English", "it": "Italian", "es": "Spanish", "fr": "French",
             "de": "German", "pt": "Portuguese", "none": "No subtitles"}


# (pipeline, job id, settings) while a job's method runs: long videos use other settings
_JOB_SETTINGS: contextvars.ContextVar[tuple[Any, str, Settings] | None] = \
    contextvars.ContextVar("job_settings", default=None)


_PROGRESS: contextvars.ContextVar[tuple[Any, Any] | None] = \
    contextvars.ContextVar("progress", default=None)


def side_by_side(*steps: Callable[[], Any]) -> None:
    """Run steps at the same time, each with this job's settings; the first step's error wins
    (all are finished first, so nothing is left half done)."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max(1, len(steps))) as pool:
        futures = [pool.submit(contextvars.copy_context().run, s) for s in steps]
    for f in futures:
        f.result()


def _job_scoped(cls):
    """Run every public ``method(self, job_id, ...)`` with that job's settings in ``self.s``
    (Settings.for_shape: vertical Shorts or horizontal long videos), so sizes, lengths and
    freshness hashes always match the job. Context variables keep parallel jobs apart."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(self, job_id, *args, **kwargs):
            cur = _JOB_SETTINGS.get()
            if cur is not None and cur[0] is self and cur[1] == job_id:
                return fn(self, job_id, *args, **kwargs)
            from .providers.commons import VIDEO_FRAME
            s = self.settings_for(job_id)
            token = _JOB_SETTINGS.set((self, job_id, s))
            frame = VIDEO_FRAME.set((s.render.width, s.render.height))
            try:
                return fn(self, job_id, *args, **kwargs)
            finally:
                VIDEO_FRAME.reset(frame)
                _JOB_SETTINGS.reset(token)
        return inner

    for name, fn in list(vars(cls).items()):
        if name.startswith("_") or name in ("paths", "settings_for", "shape") or \
                not inspect.isfunction(fn):
            continue
        params = list(inspect.signature(fn).parameters)
        if len(params) > 1 and params[1] == "job_id":
            setattr(cls, name, wrap(fn))
    return cls


@_job_scoped
class Pipeline:
    def __init__(self, studio: Studio | None = None):
        self.studio = studio or Studio()
        self.s = self.studio.settings
        # Set by the dashboard worker: progress(message, done, total)
        self.progress = None

    @property
    def progress(self) -> Callable[[str, int, int], None] | None:
        """Where this thread's work reports (two videos can be made at the same time)."""
        cur = _PROGRESS.get()
        return cur[1] if cur is not None and cur[0] is self else None

    @progress.setter
    def progress(self, fn: Callable[[str, int, int], None] | None) -> None:
        _PROGRESS.set((self, fn))

    @property
    def s(self) -> Settings:
        """The settings: the current job's (long videos differ) or the studio's."""
        cur = _JOB_SETTINGS.get()
        return cur[2] if cur is not None and cur[0] is self else self._base_s

    @s.setter
    def s(self, value: Settings) -> None:
        self._base_s = value

    def shape(self, job_id: str) -> str:
        """"short" (vertical 9:16, the default) or "long" (horizontal 16:9 YouTube video)."""
        return "long" if self._stored_options(job_id).get("shape") == "long" else "short"

    def settings_for(self, job_id: str) -> Settings:
        s = self._base_s.for_shape(self.shape(job_id))
        o = self._stored_options(job_id)
        if o.get("follow") and o.get("shape") != "long":
            # the closing line takes about 4 s of a Short: the script is that much shorter
            s = s.model_copy(deep=True)
            c = s.script
            c.target_words_min -= 10
            c.target_words_max -= 10
            c.max_estimated_s -= 4
            c.min_estimated_s = max(1, c.min_estimated_s - 4)
        if o.get("shape") == "long" and o.get("min_s"):  # s is this video's own copy
            g, c, lo = s.fivew.long, s.script, float(o["min_s"])
            g.min_s, g.target_s = lo, (lo + g.max_s) / 2
            c.min_estimated_s = lo
            c.target_words_min, c.target_words_max = s.long.new_words_min, s.long.new_words_max
        return s

    def category(self, job_id: str) -> str:
        """WHO | WHAT | WHERE | WHEN | WHY of a 5W video, or ""."""
        from .calendar import w_of
        try:
            ref = self.studio.job_input(job_id).calendar_ref or {}
        except Exception:  # noqa: BLE001 (job without input yet)
            return ""
        w = str((ref.get("extra") or {}).get("W") or "").upper() or \
            str(w_of(ref) or "").upper()
        return w if w in self._base_s.fivew.categories else ""

    def style_options(self, job_id: str, opts: dict) -> dict:
        """The current channel style, stored with the video so that finished videos keep the
        style they were made with: the series' voice and colour, the closing line, sounds."""
        w = self.category(job_id)
        new = {**opts, "style": 2, "follow": self._base_s.fivew.follow_line, "sfx": True}
        voice = self._base_s.fivew.voices.get(w)
        if voice and opts.get("voice", self._base_s.tts.voice) == self._base_s.tts.voice:
            new["voice"] = voice  # a voice chosen by the owner stays
        if opts.get("visuals") == "animated":
            new["photos"] = True
        return new

    def adopt_style(self, job_id: str, force: bool = False) -> bool:
        """Give a video that was never confirmed (or ``force``) the current style."""
        opts = self.job_options(job_id)
        if opts.get("style") or not force and self.studio.latest_approval(job_id, "final"):
            return False
        f = self.paths(job_id).root / "options.json"
        write_json(f, {**self.style_options(job_id, opts), **({"photos": opts["photos"]}
                       if opts.get("photos") is False else {})})
        self.refresh(job_id, "current channel style")
        return True

    # ------------------------------------------------- one click (one_click.py)
    def auto(self, job_id: str) -> Gate:
        """Every step up to the finished video; the owner only confirms that."""
        from . import one_click
        return one_click.run(self, job_id)

    def run_on(self, job_id: str) -> Gate:
        """Continue a job the way the studio is set: one click, or step by step."""
        return self.auto(job_id) if self._base_s.studio.one_click else self.advance(job_id)

    def confirm_view(self, job_id: str) -> dict:
        from . import one_click
        return one_click.view(self, job_id)

    def confirm(self, job_id: str, reviewer: str, notes: str = "") -> str:
        from . import one_click
        return one_click.confirm(self, job_id, reviewer, notes)

    def start_topic(self, topic_id: str) -> dict[str, str]:
        """The pair of a topic with its shared research, ready to be made (one click)."""
        from .storage import pair_gb, require_space
        require_space(self.s, pair_gb(self.s), f"producing topic {topic_id}")
        jobs = self.make_pair(topic_id)
        if not self.research(jobs["short"]).sources:
            self.prepare_research(jobs["short"], force=True)
        dst = self.paths(jobs["long"]).research
        if dst.is_file() and not self.research(jobs["long"]).sources:
            dst.unlink()  # an empty result of an earlier try
        self.share_research(jobs["short"], jobs["long"])
        return jobs

    def restyle(self, job_id: str) -> Gate:
        """Make a video again after ``adopt_style`` (script kept; a new title and scenes)."""
        from . import one_click, photos
        one_click.make_titles(self, job_id, force=True)
        if self.approval_valid(job_id, "script"):
            if self.uses_photos(job_id):
                photos.drop_automatic(self.paths(job_id))
            self.assets(job_id)
        return self.run_on(job_id)

    def make_titles(self, job_id: str) -> dict:
        from . import one_click
        return one_click.make_titles(self, job_id, force=True)

    def choose_title(self, job_id: str, title: str) -> dict:
        from . import titles
        return titles.choose(self.paths(job_id).root, title)

    def make_long(self, job_id: str) -> None:
        """Mark a new job as a horizontal long video (before its script is written)."""
        if self.script(job_id) is not None:
            raise FacelessError("this video already has a script; make a new long video "
                                "instead of changing this one")
        f = self.paths(job_id).root / "options.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        write_json(f, {**self._stored_options(job_id), "shape": "long"})

    def _progress(self, message: str, done: int = 0, total: int = 0) -> None:
        if self.progress:
            self.progress(message, done, total)

    # ------------------------------------------------------- job options
    def job_options(self, job_id: str) -> dict:
        f = self.paths(job_id).root / "options.json"
        opts = read_json(f) if f.is_file() else {}
        if "look" not in opts and self.paths(job_id).root.is_dir():
            # chosen once per video, different from the previous videos (variety)
            from . import compliance
            recent = [self._stored_options(j["id"]) for j in self.studio.list_jobs()
                      if j["id"] != job_id][-8:]
            opts["look"] = compliance.pick_look([o.get("look", "") for o in recent]) \
                if self.s.channel.vary_looks else "punchy"
            if self.s.channel.rotate_voices and "voice" not in opts:
                opts["voice"] = compliance.pick_voice(
                    [o.get("voice", "") for o in recent], self.s.channel.rotate_voices,
                    self.s.tts.voice)
            write_json(f, opts)
        opts.setdefault("subtitles", self.s.subtitles.burn_language)
        opts.setdefault("voice", self.s.tts.voice)
        opts.setdefault("shape", "short")
        if "format" not in opts:
            from .calendar import series_of
            try:
                ref = self.studio.job_input(job_id).calendar_ref
            except Exception:  # noqa: BLE001 (job without input yet)
                ref = None
            opts["format"] = series_of(ref)
        return opts

    def _stored_options(self, job_id: str) -> dict:
        f = self.paths(job_id).root / "options.json"
        return read_json(f) if f.is_file() else {}

    def look(self, job_id: str) -> dict:
        from . import compliance
        name = self.job_options(job_id).get("look", "punchy")
        look = {"name": name, **compliance.LOOKS.get(name, compliance.LOOKS["punchy"])}
        o = self._stored_options(job_id)
        if o.get("style"):  # older videos keep theirs (this is part of the render hash)
            look["transitions"] = [*look["transitions"], "circle", "rise"]
            w = self.category(job_id)
            if w:
                look["accent"] = compliance.W_COLORS[w]
            look.update(category=w, follow=o.get("follow", ""), sfx=bool(o.get("sfx")))
        return look

    def uses_photos(self, job_id: str) -> bool:
        """Real photos inside an animated video (on for new 5WKnow videos)."""
        o = self._stored_options(job_id)
        return bool(o.get("photos")) and o.get("visuals") == "animated"

    def set_job_options(self, job_id: str, subtitles: str | None = None,
                        voice: str | None = None, look: str | None = None,
                        fmt: str | None = None, photos: bool | None = None,
                        sfx: bool | None = None) -> dict:
        from . import compliance
        from .providers.tts import VOICES
        opts = self.job_options(job_id)
        if photos is not None:
            if photos and opts.get("visuals") != "animated":
                raise FacelessError("real photos are for animated videos")
            opts["photos"] = photos
        if sfx is not None:
            opts["sfx"] = sfx
        if fmt is not None:
            from .formats import FORMATS
            if fmt not in FORMATS:
                raise FacelessError(f"unknown format {fmt!r}; choose one of "
                                    f"{', '.join(FORMATS)}")
            opts["format"] = fmt
        if look is not None:
            if look not in compliance.LOOKS:
                raise FacelessError(f"unknown look {look!r}; choose one of "
                                    f"{', '.join(compliance.LOOKS)}")
            opts["look"] = look
        if voice is not None:
            if voice not in VOICES:
                raise FacelessError(f"unknown voice {voice!r}; choose one of "
                                    f"{', '.join(VOICES)}")
            opts["voice"] = voice
        if subtitles is not None:
            if subtitles not in LANGUAGES:
                raise FacelessError(f"unknown subtitle language {subtitles!r}; choose one of "
                                    f"{', '.join(LANGUAGES)}")
            opts["subtitles"] = subtitles
        write_json(self.paths(job_id).root / "options.json", opts)
        self.refresh(job_id, "options changed")
        return opts

    # ------------------------------------------------------------ artifacts
    def paths(self, job_id: str):
        return self.studio.paths(job_id)

    def script(self, job_id: str) -> Script | None:
        p = self.paths(job_id).script
        if not p.is_file():
            return None
        try:
            return Script.model_validate(read_json(p))
        except Exception as e:
            raise ValidationFailed(f"{p} is invalid: {e}",
                                   hint="fix the file or re-run 'faceless draft'") from e

    def require_script(self, job_id: str) -> Script:
        sc = self.script(job_id)
        if sc is None:
            raise GateError("no script yet", hint=f"faceless draft {job_id} --script FILE")
        return sc

    def research(self, job_id: str) -> Research:
        return research.load_research(self.paths(job_id).research)

    def timing(self, job_id: str) -> VoiceTiming | None:
        p = self.paths(job_id).timing
        return VoiceTiming.model_validate(read_json(p)) if p.is_file() else None

    def manifest(self, job_id: str) -> AssetManifest | None:
        return assets_mod.load_manifest(self.paths(job_id))

    def captions(self, job_id: str) -> CaptionTrack | None:
        p = self.paths(job_id).captions_json
        return CaptionTrack.model_validate(read_json(p)) if p.is_file() else None

    # --------------------------------------------------------------- hashes
    def tts_config(self, job_id: str):
        """The TTS settings for a job: the global ones with the job's chosen voice."""
        v = self.job_options(job_id)["voice"]
        return self.s.tts.model_copy(update={"voice": v, "lang_code": v[0]})

    def _tts_settings(self, job_id: str) -> dict:
        t = self.tts_config(job_id)
        follow = self._stored_options(job_id).get("follow")
        return {"voice": t.voice, "speed": t.speed, "lang": t.lang_code,
                "pause": t.pause_between_scenes_ms, "tail": t.tail_silence_ms,
                "lufs": t.narration_lufs, "repo": t.kokoro_repo,
                **({"follow": follow} if follow else {})}

    def _spoken_follow(self, job_id: str) -> str:
        fw = self._base_s.fivew
        line = self._stored_options(job_id).get("follow") or ""
        return line.replace(fw.brand, fw.spoken_brand) if fw.spoken_brand else line

    def script_hash(self, job_id: str) -> str | None:
        return files_hash(self.paths(job_id).script)

    def script_approval_hash(self, job_id: str) -> str | None:
        p = self.paths(job_id)
        h = files_hash(p.script)
        if h is None:
            return None
        return hash_obj({"script": h, "research": files_hash(p.research)})

    def voice_input_hash(self, job_id: str, provider_key: str) -> str | None:
        sh = self.script_hash(job_id)
        return None if sh is None else hash_obj({"script": sh, "provider": provider_key,
                                                 "tts": self._tts_settings(job_id)})

    def voice_output_hash(self, job_id: str) -> str | None:
        p = self.paths(job_id)
        return files_hash(p.narration, p.timing)

    def assets_input_hash(self, job_id: str) -> str | None:
        sc = self.script(job_id)
        if sc is None:
            return None
        if self.job_options(job_id).get("visuals") == "animated":  # text drives the scenes
            parts = ["animated", [[x.id, x.narration, x.overlay] for x in sc.scenes],
                     self.verified_claim_ids(job_id)]
            return hash_obj([*parts, "photos"] if self.uses_photos(job_id) else parts)
        return hash_obj([[x.id, x.visual, x.search_terms, x.overlay] for x in sc.scenes])

    def assets_output_hash(self, job_id: str) -> str | None:
        return files_hash(self.paths(job_id).manifest)

    def subtitles_input_hash(self, job_id: str) -> str | None:
        vo, sh = self.voice_output_hash(job_id), self.script_hash(job_id)
        if vo is None or sh is None:
            return None
        sub = self.s.subtitles.model_dump(exclude={"fallback_model", "burn_language"})
        sub["language"] = self.job_options(job_id)["subtitles"]
        return hash_obj({"voice": vo, "script": sh, "subs": sub,
                         "W": self.s.render.width, "H": self.s.render.height})

    def subtitles_output_hash(self, job_id: str) -> str | None:
        p = self.paths(job_id)
        return files_hash(p.captions_json, p.ass)

    def _render_settings(self) -> dict:
        return self.s.render.model_dump(exclude={"encoder", "scene_timeout_s", "final_timeout_s"})

    def render_input_hash(self, job_id: str, preview: bool = False) -> str | None:
        voice_h, assets_h = self.voice_output_hash(job_id), self.assets_output_hash(job_id)
        sc = self.script(job_id)
        if voice_h is None or assets_h is None or sc is None:
            return None
        return hash_obj({"voice": voice_h, "assets": assets_h, "script": self.script_hash(job_id),
                         "subs": self.subtitles_output_hash(job_id), "preview": preview,
                         "look": self.look(job_id),
                         "render": self._render_settings(), "font": str(self.s.font_file()),
                         "title": sc.title})

    def render_output_hash(self, job_id: str, preview: bool = False) -> str | None:
        p = self.paths(job_id)
        return files_hash(p.preview if preview else p.final)

    def final_approval_hash(self, job_id: str) -> str | None:
        p = self.paths(job_id)
        h = files_hash(p.final, p.srt, p.script, p.manifest, p.render_dir / "cover.png")
        return h

    def export_output_hash(self, job_id: str) -> str | None:
        d = self.paths(job_id).export_dir
        if not d.is_dir():
            return None
        files = sorted(f for f in d.iterdir() if f.is_file())
        return files_hash(*files) if files else None

    # ------------------------------------------------------------ freshness
    def stage_fresh(self, job_id: str, stage: str) -> bool:
        run = self.studio.last_run(job_id, stage, "ok")
        if not run:
            return False
        if stage == "voice":
            expected_in = self.voice_input_hash(job_id, run["details"].get("provider_key", ""))
            out = self.voice_output_hash(job_id)
        elif stage == "assets":
            expected_in, out = self.assets_input_hash(job_id), self.assets_output_hash(job_id)
        elif stage == "subtitles":
            expected_in = self.subtitles_input_hash(job_id)
            out = self.subtitles_output_hash(job_id)
        elif stage == "render":
            expected_in = self.render_input_hash(job_id)
            out = self.render_output_hash(job_id)
        elif stage == "export":
            expected_in = self.final_approval_hash(job_id)
            out = self.export_output_hash(job_id)
        else:
            raise ValueError(stage)
        return (expected_in is not None and out is not None and run["input_hash"] == expected_in
                and run["output_hash"] == out)

    def approval_valid(self, job_id: str, kind: str) -> bool:
        appr = self.studio.latest_approval(job_id, kind)
        if not appr:
            return False
        current = {"script": self.script_approval_hash, "assets": self.assets_output_hash,
                   "final": self.final_approval_hash,
                   "evidence": self.evidence_input_hash}[kind](job_id)
        return current is not None and appr["artifact_hash"] == current

    # ---------------------------------------------------------------- state
    def _achieved_state(self, job_id: str) -> JobState:
        if not self.paths(job_id).script.is_file():
            return JobState.DRAFT
        if not self.approval_valid(job_id, "script"):
            return JobState.RESEARCH_REVIEW
        if not (self.stage_fresh(job_id, "voice") and self.stage_fresh(job_id, "assets")
                and self.approval_valid(job_id, "assets")):
            return JobState.SCRIPT_APPROVED
        if not (self.stage_fresh(job_id, "subtitles") and self.stage_fresh(job_id, "render")):
            return JobState.ASSETS_READY
        if not self.approval_valid(job_id, "final"):
            return JobState.RENDERED
        if not self.stage_fresh(job_id, "export"):
            return JobState.FINAL_APPROVED
        return JobState.EXPORTED

    def derive_state(self, job_id: str) -> tuple[JobState, str | None, str | None]:
        """Achieved state, overlaid with FAILED if a stage's latest run failed."""
        for st in ["research", "draft", *STAGES]:
            last = self.studio.last_run(job_id, st)
            if last and last["status"] == "failed":
                # an attempt that failed with other inputs (e.g. another voice) does not
                # count while the stage's current result is still valid
                if st in STAGES and self.stage_fresh(job_id, st):
                    continue
                return JobState.FAILED, st, last["error"]
        return self._achieved_state(job_id), None, None

    def refresh(self, job_id: str, note: str = "") -> JobState:
        state, fstage, err = self.derive_state(job_id)
        self.studio.set_state(job_id, state, note=note, failed_stage=fstage, error=err)
        return state

    def effective_state(self, job_id: str) -> JobState:
        """What has actually been achieved, ignoring a FAILED overlay."""
        return self._achieved_state(job_id)

    def at_least(self, job_id: str, state: JobState) -> bool:
        return STATE_ORDER.index(self.effective_state(job_id)) >= STATE_ORDER.index(state)

    # ---------------------------------------------------------- stage runner
    def _run_stage(self, job_id: str, stage: str, input_hash: str | None,
                   fn: Callable[[StageMetrics], dict], output_hash: Callable[[], str | None],
                   device: str = "cpu") -> StageOutcome:
        self.studio.get_job(job_id)
        started = utcnow()
        mon = StageMonitor(device=device, sample_interval_s=self.s.resources.sample_interval_s)
        err: BaseException | None = None
        details: dict = {}
        with mon:
            try:
                details = fn(mon.metrics) or {}
            except BaseException as e:  # record, then re-raise
                err = e
        m = mon.metrics
        if err is not None:
            msg = f"{type(err).__name__}: {err}"
            self.studio.record_stage(job_id, stage, "failed", started, m.duration_s,
                                     input_hash, None, m.as_dict(), m.fallbacks,
                                     {"traceback": traceback.format_exc(limit=6)[-4000:]},
                                     msg[:2000])
            self.refresh(job_id, note=f"{stage} failed")
            raise err
        out_hash = output_hash()
        self.studio.record_stage(job_id, stage, "ok", started, m.duration_s, input_hash,
                                 out_hash, m.as_dict(), m.fallbacks, details)
        self.refresh(job_id, note=f"{stage} ok")
        return StageOutcome(stage, details, m.as_dict(), m.fallbacks)

    # ======================================================== M2: scripts
    def calendar_research_cell(self, job_id: str) -> str:
        """Research cell from the *current* calendar row (re-imports win), else the
        snapshot taken when the job was created."""
        job = self.studio.job_input(job_id)
        extra = (job.calendar_ref or {}).get("extra") or {}
        if job.day is not None:
            row = self.studio.db.one("SELECT extra FROM calendar WHERE day = ?", (job.day,))
            if row:
                import json as _json
                extra = _json.loads(row["extra"] or "{}")
        hints = [h.lower() for h in self.s.research.calendar_column_hints]
        for col, val in extra.items():
            if val and any(h in str(col).lower() for h in hints):
                return str(val)
        return ""

    def prepare_research(self, job_id: str, force: bool = False) -> StageOutcome | None:
        """Build research.json from the calendar's research cell (or Wikipedia if empty).

        Never overwrites research you already have unless ``force``.
        """
        p = self.paths(job_id)
        if p.research.is_file() and not force:
            return None
        job = self.studio.job_input(job_id)
        cell = self.calendar_research_cell(job_id)
        cfg = self.s.research

        # ranked / facts videos need five items, so they read more of each source
        chars = cfg.excerpt_chars if self.job_options(job_id)["format"] == "why" \
            else min(4000, cfg.excerpt_chars * 3)  # Source.excerpt holds at most 4000

        sources = cfg.max_sources if chars == cfg.excerpt_chars else max(cfg.max_sources, 6)
        if self.topic_id(job_id):  # 5WKnow: the evidence gate needs the fullest text
            chars, sources = 4000, max(cfg.max_sources, 4)

        def fn(metrics: StageMetrics) -> dict:
            metrics.device = "network"
            if ready := self.prepared(job_id):
                r = prepared.research(ready, job.topic, 4000)
                if r.sources:
                    research.save_research(p.research, r)
                    return {"sources": [s.id for s in r.sources], "claims": 0,
                            "log": ["sources prepared in advance"], "from_calendar": False}
            extra = (job.calendar_ref or {}).get("extra") or {}
            wiki = research.wikipedia_sources
            if self.topic_id(job_id) and extra.get("Subject"):  # 5WKnow: the subject's article
                def wiki(topic, max_chars, _s=str(extra["Subject"]), _c=str(extra.get("W", ""))):
                    given = self._given_source(job_id, topic, max_chars)
                    found = research.subject_sources(_s, topic, _c, max_chars=max_chars)
                    out = given + [x for x in found if all(x.url != g.url for g in given)]
                    n = 0
                    for x in out[:3]:
                        if x.id.startswith("W"):
                            n += 1
                            x.id = f"W{n}"
                    return out[:3]
            from concurrent.futures import ThreadPoolExecutor

            from . import websearch
            subject = str(extra.get("Subject") or "")
            with ThreadPoolExecutor(1) as pool:  # the search runs while Wikipedia answers
                web = pool.submit(websearch.search, job.topic, self._base_s.cache_dir,
                                  self._base_s.locks_dir) if cfg.web_results else None
                r, log_lines = research.build_research(
                    job.topic, cell, sources, chars, cfg.auto_wikipedia, wiki=wiki)
                results, note = web.result() if web else ([], "")
            if results:
                self._progress("Reading the web results", 0, 0)
                found, more = websearch.web_sources(job.topic, subject, results, r.sources,
                                                    cfg.web_results, chars)
                r.sources += found
                log_lines += [note, *more]
            elif note:
                log_lines.append(note)
            # Wikipedia's own references fill up to the wanted number of other sites
            wanted = min(3, cfg.second_sources) if results else cfg.second_sources
            missing = wanted - sum(
                1 for s in r.sources if s.url and "wikipedia.org" not in str(s.url))
            if missing > 0 and r.sources:
                from .evidence import reference_sources
                more_src, more = reference_sources(r, job.topic, missing, pause_s=0.2)
                r.sources += more_src
                log_lines += more
            research.save_research(p.research, r)
            return {"sources": [s.id for s in r.sources], "claims": len(r.claims),
                    "log": log_lines, "from_calendar": bool(cell)}

        return self._run_stage(job_id, "research", None, fn, lambda: files_hash(p.research))

    def prepared(self, job_id: str) -> dict | None:
        """What was prepared in advance for this video's topic (prepared.py), if anything."""
        return prepared.load(self._base_s.content_dir, self.topic_id(job_id),
                             self.studio.job_input(job_id).topic)

    def draft_prepared(self, job_id: str) -> bool:
        """Use the script prepared for this topic; False when there is none."""
        ready = self.prepared(job_id)
        sc = prepared.script(ready, self.shape(job_id), self.research(job_id)) if ready else None
        if sc is None:
            return False
        self.draft(job_id, script=sc)
        return True

    def _given_source(self, job_id: str, question: str, max_chars: int) -> list:
        """The source the owner gave for a topic (content/topic_sources.json), read first."""
        f = self._base_s.content_dir / "topic_sources.json"
        entry = read_json(f).get(self.topic_id(job_id) or "") if f.is_file() else None
        if not entry or entry["question"] != question:
            return []  # none, or the question was changed since
        url = str(entry["url"])
        try:
            return [research.fetch_any(url, "W1" if "wikipedia.org" in url else "E9",
                                       topic=question, max_chars=max_chars)]
        except (FacelessError, OSError, httpx.HTTPError) as e:
            log.warning("source %s: %s", url, e)
            return []

    def searched(self, job_id: str) -> bool:
        """The sources were found with the web search (or are the owner's: left alone)."""
        ids = [s.id for s in self.research(job_id).sources]
        run = self.studio.last_run(job_id, "research", "ok")
        if run and any("web search" in x for x in run["details"].get("log", [])):
            return True  # searched, even if the search was resting
        return not self._base_s.research.web_results or any(i.startswith("G") for i in ids) or \
            any(not re.fullmatch(r"[WEF]\d+", i) for i in ids)

    def refresh_research(self, job_id: str) -> None:
        """Look for sources again; what was found before stays when nothing better is."""
        if any(not re.fullmatch(r"[WEFG]\d+", s.id) for s in self.research(job_id).sources):
            return  # the owner's own sources
        f = self.paths(job_id).research
        before = f.read_bytes() if f.is_file() else None
        try:
            self._progress("Searching the sources again", 0, 0)
            self.prepare_research(job_id, force=True)
        except FacelessError as e:
            log.warning("sources of %s: %s", job_id, e)
        if before is not None and (not f.is_file() or not self.research(job_id).sources):
            f.write_bytes(before)

    def rewrite(self, job_id: str) -> Gate:
        """A new script by the AI, then the video from it (one click)."""
        from . import one_click
        one_click.write(self, job_id)
        return self.auto(job_id)

    def evidence_input_hash(self, job_id: str) -> str | None:
        """What an evidence check covers: the script and the research it was checked on."""
        return self.script_approval_hash(job_id)

    def evidence(self, job_id: str) -> dict:
        """Evidence gate: check every claim of the script against the sources, save
        evidence.json (with the hash of the script + research it checked), and update the
        topic's combined status (both videos must pass, see ``topic_evidence_status``)."""
        from .evidence import check_evidence, source_text
        res = self.research(job_id)
        texts = {s.id: f"{s.title}. {source_text(s, self.s.cache_dir)}" for s in res.sources} \
            if self.s.research.full_text_evidence else None
        rep = check_evidence(self.require_script(job_id), res,
                             self.s.research.min_independent_sites, texts,
                             question=self.studio.job_input(job_id).topic).to_dict()
        rep["inputs_hash"] = self.evidence_input_hash(job_id)
        write_json(self.paths(job_id).root / "evidence.json", rep)
        self._sync_topic_evidence(job_id, f"evidence check of {job_id}")
        return rep

    def strengthen_evidence(self, job_id: str, max_new: int = 4) -> dict:
        """Figure claims with fewer than two independent sites: add the sources Wikipedia
        cites where it states those figures (evidence.figure_sources), then check again.
        For a 5WKnow pair the new sources go into both videos' research (shared)."""
        from . import quantities as Q
        from .evidence import figure_sources
        rep = self.current_evidence(job_id) or self.evidence(job_id)
        sc = self.require_script(job_id)
        texts = {c.id: c.text for c in sc.claims}
        weak = [(c["claim_id"], texts[c["claim_id"]]) for c in rep["claims"]
                if c["status"] in ("single_source", "unsupported") and c["claim_id"] in texts
                and any(q.kind not in ("year", "decade") for q in Q.parse(texts[c["claim_id"]]))]
        if not weak:
            return {"added": [], "status": rep["status"], "log": ["no figure claim to strengthen"]}
        res = self.research(job_id)
        from .evidence import site_of
        have = {site_of(str(s.url)) for s in res.sources if s.url}
        new, log = figure_sources(res, weak, have, max_new=max_new)
        if not new:
            return {"added": [], "status": rep["status"], "log": log}
        targets = [job_id]
        tid = self.topic_id(job_id)
        if tid:
            targets = [r["job_id"] for r in self.studio.db.all(
                "SELECT job_id FROM topic_jobs WHERE topic_id = ?", (tid,))] or [job_id]
        status = rep["status"]
        for jid in targets:
            r = self.research(jid)
            known = {str(s.url) for s in r.sources}
            used = {s.id for s in r.sources}
            for s in new:
                if str(s.url) in known:
                    continue
                n = 1
                while f"F{n}" in used:
                    n += 1
                added = s.model_copy(update={"id": f"F{n}"})
                used.add(added.id)
                r.sources.append(added)
            research.save_research(self.paths(jid).research, r)
            self.refresh(jid, "research: figure sources added")
            if self.script(jid):
                st = self.evidence(jid)["status"]
                if jid == job_id:
                    status = st
        return {"added": [str(s.url) for s in new], "status": status, "log": log}

    def current_evidence(self, job_id: str) -> dict | None:
        """The evidence report, only if it was made for the current script + research."""
        f = self.paths(job_id).root / "evidence.json"
        if not f.is_file():
            return None
        rep = read_json(f)
        h = self.evidence_input_hash(job_id)
        return rep if h is not None and rep.get("inputs_hash") == h else None

    def verified_claim_ids(self, job_id: str) -> list[str]:
        rep = self.current_evidence(job_id)
        return sorted(c["claim_id"] for c in (rep or {}).get("claims", [])
                      if c["status"] in ("verified", "primary"))

    def evidence_state(self, job_id: str) -> dict:
        """The job's evidence result *now*: missing | stale (script or research changed
        since the check) | insufficient | verified | accepted (owner accepted the listed
        problems for exactly this script + research)."""
        f = self.paths(job_id).root / "evidence.json"
        if not f.is_file():
            return {"status": "missing", "current": False, "problems": []}
        rep = read_json(f)
        current = rep.get("inputs_hash") is not None and \
            rep.get("inputs_hash") == self.evidence_input_hash(job_id)
        status = rep.get("status", "insufficient") if current else "stale"
        if status == "insufficient" and self.approval_valid(job_id, "evidence"):
            status = "accepted"
        return {"status": status, "current": current, "problems": rep.get("problems", []),
                "checked": rep.get("checked")}

    def accept_evidence(self, job_id: str, reason: str, reviewer: str | None = None) -> dict:
        """The owner fact-checked the open problems by hand and accepts them, for exactly
        this script + research (any later change invalidates the acceptance)."""
        if len(reason.strip()) < 10:
            raise ValidationFailed("say what you checked (at least 10 characters)")
        st = self.evidence_state(job_id)
        if st["status"] in ("missing", "stale"):
            raise GateError("run the evidence check on the current script first",
                            hint=f"faceless evidence {job_id}")
        h = self.evidence_input_hash(job_id)
        assert h
        self.studio.approve(job_id, "evidence", h, reviewer, reason,
                            {"problems": st["problems"]})
        self._sync_topic_evidence(job_id, f"evidence accepted for {job_id}")
        return self.evidence_state(job_id)

    def topic_evidence_status(self, topic_id: str) -> str:
        """Combined status of a topic's Short and long video. ``verified`` only when both
        current checks pass; ``insufficient`` when a current check fails; ``stale`` when a
        check no longer matches its script; ``accepted`` when the owner accepted problems."""
        rows = self.studio.db.all("SELECT job_id FROM topic_jobs WHERE topic_id = ?",
                                  (topic_id,))
        states = [self.evidence_state(r["job_id"])["status"] for r in rows]
        if len(states) < 2 or "missing" in states:
            return "insufficient" if "insufficient" in states else "unverified"
        if "insufficient" in states:
            return "insufficient"
        if "stale" in states:
            return "stale"
        return "verified" if all(x == "verified" for x in states) else "accepted"

    def _sync_topic_evidence(self, job_id: str, reason: str) -> None:
        tid = self.topic_id(job_id)
        if not tid:
            return
        from .topics import revise
        try:
            revise(self.studio.db, tid, reason,
                   research_status=self.topic_evidence_status(tid))
        except Exception as e:  # noqa: BLE001 (topic not imported: report only)
            log.warning("topic %s not updated: %s", tid, e)

    def make_pair(self, topic_id: str) -> dict[str, str]:
        """The Short and the long video for a 5WKnow topic (created once; again returns the
        same jobs). Both are animated, share one research file and one evidence check.

        Concurrency-safe: a per-topic cross-process lock serialises callers, and a job is
        only kept when its ``topic_jobs`` row is written; a job directory left by a crash
        (no row) is removed by ``reconcile_pairs``."""
        from .topics import get_topic, revise
        with file_lock(self.s.locks_dir, f"topic-{topic_id}", "make_pair", 120):
            t = get_topic(self.studio.db, topic_id)
            jobs = {r["format"]: r["job_id"] for r in self.studio.db.all(
                "SELECT format, job_id FROM topic_jobs WHERE topic_id = ?", (topic_id,))}
            ref = {"topic_id": topic_id, "source_file": self._base_s.fivew.topics_file,
                   "sheet": None, "row": None, "original_topic": t["original_question"],
                   "extra": {"W": t["category"], "Series": "why", "Domain": t["domain"],
                             "Subject": t["subject"]}}
            for fmt in ("short", "long"):
                if fmt in jobs:
                    continue
                j = self.studio.create_job(t["question"], None, t["date"], ref,
                                           notes=f"5WKnow {topic_id} ({fmt})")
                try:
                    if fmt == "long":
                        self.make_long(j.id)
                    f = self.paths(j.id).root / "options.json"
                    opts = {**self._stored_options(j.id), "visuals": "animated",
                            "format": "why", "photos": True}
                    if fmt == "long" and self._base_s.long.new_min_s:
                        opts["min_s"] = self._base_s.long.new_min_s
                    write_json(f, self.style_options(j.id, opts))
                    self.studio.db.execute(
                        "INSERT INTO topic_jobs(topic_id, format, job_id, created) "
                        "VALUES (?,?,?,?)", (topic_id, fmt, j.id, utcnow()))
                except BaseException:
                    self._discard_job(j.id)  # never leave a half-made job behind
                    raise
                jobs[fmt] = j.id
            if t["status"] == "planned":
                revise(self.studio.db, topic_id, "short and long jobs created",
                       status="researching")
        return jobs

    def _discard_job(self, job_id: str) -> None:
        """Remove a job that never became part of a topic pair (no artifacts of value)."""
        db = self.studio.db
        with db.connect() as c:
            for table in ("transitions", "stage_runs", "approvals"):
                c.execute(f"DELETE FROM {table} WHERE job_id = ?", (job_id,))  # noqa: S608
            c.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        shutil.rmtree(self.paths(job_id).root, ignore_errors=True)

    def reconcile_pairs(self, dry_run: bool = True) -> list[str]:
        """Jobs created for a 5WKnow topic that never got their ``topic_jobs`` row (crash
        between the two steps) and have no script yet: listed, and removed unless dry_run."""
        linked = {r["job_id"] for r in self.studio.db.all(
            "SELECT job_id FROM topic_jobs UNION SELECT job_id FROM topic_jobs_history")}
        orphans = []
        for row in self.studio.list_jobs():
            if row["id"] in linked or not self.topic_id(row["id"]):
                continue
            if self.paths(row["id"]).script.is_file():
                continue  # has work in it: leave for the owner
            orphans.append(row["id"])
            if not dry_run:
                self._discard_job(row["id"])
        return orphans

    def produce_topic(self, topic_id: str, on_step: Callable[[str], None] | None = None
                      ) -> dict[str, Any]:
        """Both videos of a topic up to script review: create the pair, research once,
        write the Short and the long script, then run the evidence check on each."""
        from .storage import pair_gb, require_space
        require_space(self.s, pair_gb(self.s), f"producing topic {topic_id}")
        jobs = self.make_pair(topic_id)
        self.prepare_research(jobs["short"])
        self.share_research(jobs["short"], jobs["long"])
        evidence: dict[str, str | None] = {}
        for fmt in ("short", "long"):
            jid = jobs[fmt]
            self.advance(jid, on_step=(lambda m, f=fmt: on_step(f"{f}: {m}")) if on_step
                         else None)
            evidence[fmt] = self.evidence(jid)["status"] if self.script(jid) else None
        # figure claims short of a second site: follow Wikipedia's citations once
        for fmt in ("short", "long"):
            if evidence.get(fmt) == "insufficient":
                try:
                    self.strengthen_evidence(jobs[fmt])
                except Exception as e:  # noqa: BLE001 (network: the gate stays closed)
                    log.warning("figure sources for %s: %s", jobs[fmt], e)
        evidence = {f: self.evidence_state(j)["status"] if self.script(j) else None
                    for f, j in jobs.items()}
        return {"jobs": jobs, "evidence": evidence}

    def thumbnails(self, job_id: str, use_llm: bool = True) -> dict:
        """Generate, check and choose this video's thumbnails (thumbnails/ in the job)."""
        from . import thumbnails
        info = thumbnails.job_inputs(self, job_id)
        f = self.paths(job_id).root / "hooks.json"  # written with the script (one click)
        old = read_json(f) if f.is_file() else {}
        hooks = [(t, hl) for t, hl in old["hooks"]] \
            if use_llm and old.get("script") == self.script_hash(job_id) else None
        return thumbnails.generate(self.s, self.paths(job_id).root,
                                   self.require_script(job_id), self.scene_plan(job_id),
                                   info["category"], info["question"], info["subject"],
                                   use_llm, context=info["context"], hooks=hooks)

    def write_hooks(self, job_id: str) -> None:
        """The thumbnail hooks of the current script (used once by ``thumbnails``)."""
        from . import thumbnails
        sc, info = self.require_script(job_id), thumbnails.job_inputs(self, job_id)
        hooks = thumbnails.llm_headlines(self.s, sc, info["question"],
                                         sc.platform.youtube_title or sc.title)
        if hooks:
            write_json(self.paths(job_id).root / "hooks.json",
                       {"script": self.script_hash(job_id), "hooks": hooks})

    def share_research(self, src_job: str, dst_job: str) -> bool:
        """Copy research.json (same evidence for both formats); False if already there."""
        src, dst = self.paths(src_job).research, self.paths(dst_job).research
        if dst.is_file() or not src.is_file():
            return False
        shutil.copyfile(src, dst)
        self.refresh(dst_job, "research shared with the short")
        return True

    def topic_id(self, job_id: str) -> str | None:
        """The 5WKnow topic a job was made for (None for other jobs)."""
        try:
            ref = self.studio.job_input(job_id).calendar_ref or {}
        except Exception:  # noqa: BLE001
            return None
        return ref.get("topic_id")

    def set_research(self, job_id: str, research_file: Path) -> Research:
        r = research.load_research(user_file(research_file))
        research.save_research(self.paths(job_id).research, r)
        self.refresh(job_id, "research updated")
        return r

    def draft(self, job_id: str, script_file: Path | None = None,
              research_file: Path | None = None, title: str | None = None,
              use_llm: bool = False, pasted_text: str | None = None,
              script: Script | None = None) -> StageOutcome:
        job = self.studio.job_input(job_id)
        p = self.paths(job_id)
        if research_file:
            self.set_research(job_id, research_file)
        res = self.research(job_id)
        if script_file is None and pasted_text is None and script is None and not use_llm:
            raise FacelessError("give --script FILE, --text, or --llm")
        if use_llm and script_file is None and pasted_text is None and not res.sources:
            raise GateError(
                "no research recorded: the LLM may only write from supplied research",
                hint=f"faceless research init {job_id}; add sources/claims; or pass "
                "--research FILE")

        def fn(metrics: StageMetrics) -> dict:
            from .providers.llm import ManualScriptProvider, OllamaScriptProvider, parse_text_script
            if script is not None:
                sc = script
                metrics.device = "none"
            elif script_file is not None:
                sc = ManualScriptProvider().load(user_file(script_file), title)
                metrics.device = "none"
            elif pasted_text is not None:
                sc = parse_text_script(pasted_text, title)
                metrics.device = "none"
            elif use_llm:
                prov = OllamaScriptProvider(self.s.llm, self.s.resources, self.s.locks_dir)
                light = self.job_options(job_id).get("visuals") == "animated"
                texts = None
                if light and self.s.research.full_text_evidence:
                    # the whole pages: more facts than the research excerpts hold
                    from concurrent.futures import ThreadPoolExecutor

                    from .evidence import source_text
                    with ThreadPoolExecutor(4) as pool:
                        texts = dict(zip([x.id for x in res.sources], pool.map(
                            lambda x: source_text(x, self._base_s.cache_dir), res.sources),
                            strict=True))
                sc = prov.generate(job.topic, res, self.s.channel.name,
                                   self.s.script.target_words_min,
                                   self.s.script.target_words_max, metrics,
                                   fmt=self.job_options(job_id)["format"],
                                   long_form=self.s.long if self.shape(job_id) == "long"
                                   else None,
                                   light=light, texts=texts)
                sc.provider_meta["unload_verified"] = getattr(prov, "last_unload_verified",
                                                              None)
            else:
                raise FacelessError("give --script FILE, --text, or --llm")
            from .formats import paragraph_badges
            if not any(x.badge for x in sc.scenes):  # scripts you write: "Number five: …"
                for x, b in zip(sc.scenes, paragraph_badges(
                        [x.narration for x in sc.scenes], self.job_options(job_id)["format"]),
                        strict=True):
                    x.badge = b
            report = research.check_script(sc, res, self.s.script)
            if p.script.is_file():
                p.drafts.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
                shutil.copy2(p.script, p.drafts / f"script-{stamp}.json")
            write_json(p.script, sc.model_dump(mode="json"))
            self._write_script_review(job_id, sc, res, report)
            return {"provider": sc.provider, "words": report.words, "errors": report.errors,
                    "warnings": report.warnings, "flagged": report.flagged_claims,
                    "provider_meta": sc.provider_meta}

        return self._run_stage(job_id, "draft", None, fn, lambda: self.script_hash(job_id))

    def _write_script_review(self, job_id: str, sc: Script, res: Research,
                             report: research.ScriptReport) -> Path:
        lines = [f"# Script review: {sc.title}", "", f"Provider: {sc.provider}",
                 f"Words: {report.words} (≈{report.est_seconds}s spoken)", ""]
        for label, items in (("Errors", report.errors), ("Warnings", report.warnings),
                             ("Claims needing review", report.flagged_claims),
                             ("Research problems", research.research_problems(res))):
            lines.append(f"## {label}")
            lines += [f"- {x}" for x in items] or ["- none"]
            lines.append("")
        lines.append("## Scenes")
        for s in sc.scenes:
            lines += [f"### {s.id}", s.narration, "",
                      f"*visual:* {s.visual or '-'} · *terms:* {', '.join(s.search_terms) or '-'}"
                      f" · *overlay:* {s.overlay or '-'} · *claims:* "
                      f"{', '.join(s.claim_ids) or '-'}", ""]
        lines.append("## Sources")
        for src in res.sources:
            lines.append(f"- [{src.id}] {src.title} — {src.publisher} ({src.published or '?'}) "
                         f"{src.url or ''}")
        out = self.paths(job_id).review_dir / "script_review.md"
        atomic_write_text(out, "\n".join(lines) + "\n")
        return out

    def review_script(self, job_id: str) -> dict:
        sc = self.require_script(job_id)
        res = self.research(job_id)
        report = research.check_script(sc, res, self.s.script)
        path = self._write_script_review(job_id, sc, res, report)
        return {"script": sc, "report": report, "research_problems":
                research.research_problems(res), "review_file": str(path),
                "approved": self.approval_valid(job_id, "script")}

    def approve_script(self, job_id: str, reviewer: str | None = None,
                       acknowledge_flags: bool = False, notes: str = "") -> str:
        sc = self.require_script(job_id)
        res = self.research(job_id)
        report = research.check_script(sc, res, self.s.script)
        if report.errors:
            raise GateError("script has errors: " + "; ".join(report.errors))
        if report.flagged_claims and not acknowledge_flags:
            raise GateError(
                f"{len(report.flagged_claims)} claim(s) need review:\n  - "
                + "\n  - ".join(report.flagged_claims),
                hint="fix the claims/research, or pass --acknowledge-flags after you have "
                "fact-checked them yourself")
        h = self.script_approval_hash(job_id)
        assert h
        self.studio.approve(job_id, "script", h, reviewer, notes, {
            "words": report.words, "flagged_claims_acknowledged": report.flagged_claims,
            "research_problems": research.research_problems(res), "warnings": report.warnings})
        self.refresh(job_id, "script approved")
        return h

    # ========================================================= M3: voice
    def voice(self, job_id: str, provider: str | None = None,
              narration_file: Path | None = None, tts: Any = None) -> StageOutcome:
        """``tts`` lets tests inject a provider object; normal use selects by name."""
        if not self.approval_valid(job_id, "script"):
            raise GateError("script is not approved (or changed since approval)",
                            hint=f"faceless review-script {job_id}; faceless approve-script "
                            f"{job_id}")
        sc = self.require_script(job_id)
        p = self.paths(job_id)
        if narration_file is not None:
            src = user_file(narration_file)
            key = f"user:{sha256_file(src)}"

            def fn(metrics: StageMetrics) -> dict:
                metrics.device = "none"
                vt, d = voice.import_user_narration(self.s, p, sc, src)
                return {**d, "provider_key": key, "provider": "user"}
        else:
            from .providers.tts import get_tts
            tts = tts or get_tts(self.tts_config(job_id), provider)
            key = f"{tts.name}:{tts.model_id()}"

            def fn(metrics: StageMetrics) -> dict:
                metrics.device = self.s.tts.device if tts.name == "kokoro" else "cpu"
                vt, d = voice.synthesize_narration(self.s, p, sc, tts, self._progress,
                                                   self._spoken_follow(job_id))
                if d.get("speedup", 1.0) > 1.0:
                    gate = self.s.duration_gate().describe()
                    metrics.fallbacks.append(f"narration sped up x{d['speedup']:.3f} to stay "
                                             f"within the {gate} limit")
                if tts.demo:
                    metrics.fallbacks.append(f"demo voice ({tts.name}); not publishable")
                return {**d, "provider_key": key, "provider": tts.name, "demo": tts.demo}

        return self._run_stage(job_id, "voice", self.voice_input_hash(job_id, key), fn,
                               lambda: self.voice_output_hash(job_id))

    # ======================================================== M4: assets
    def assets(self, job_id: str, pexels: bool | None = None, rebuild: bool = False,
               ai_images: bool | None = None, comfy_transport: Any = None) -> StageOutcome:
        if not self.approval_valid(job_id, "script"):
            raise GateError("script is not approved", hint=f"faceless approve-script {job_id}")
        sc = self.require_script(job_id)
        p = self.paths(job_id)
        use_pexels = self.s.stock.pexels_enabled if pexels is None else pexels
        if ai_images is None:
            ai_images = self.s.comfyui.enabled and self.s.comfyui.use_by_default

        topic = self.studio.job_input(job_id).topic
        if self.job_options(job_id).get("visuals") == "animated":
            return self._animated_assets(job_id)

        def fn(metrics: StageMetrics) -> dict:
            metrics.device = "cuda" if ai_images else "network"
            m, stats = assets_mod.build_manifest(self.s, self.studio.db, p, sc, use_pexels,
                                                 keep_existing=not rebuild,
                                                 ai_images=ai_images,
                                                 comfy_transport=comfy_transport, topic=topic,
                                                 progress=self._progress)
            metrics.fallbacks += stats["errors"][:5]
            return {**stats, "scenes": [(a.scene_id, a.provider, a.template or a.library_id)
                                        for a in m.scenes]}

        return self._run_stage(job_id, "assets", self.assets_input_hash(job_id), fn,
                               lambda: self.assets_output_hash(job_id))

    def scene_plan(self, job_id: str):
        """The job's scene plan (scene_plan.json), or None for photo videos."""
        f = self.paths(job_id).root / "scene_plan.json"
        if not f.is_file():
            return None
        from .scene_plan import validate_plan
        return validate_plan(read_json(f))

    def _animated_assets(self, job_id: str, search: bool = True) -> StageOutcome:
        """5WKnow videos: plan one animated scene per narration scene (deterministic, all
        on-screen text verbatim from the approved script) and build the manifest."""
        from .scene_plan import plan_scenes
        sc, p = self.require_script(job_id), self.paths(job_id)
        job = self.studio.job_input(job_id)
        ref = job.calendar_ref or {}
        w = str((ref.get("extra") or {}).get("W") or "WHY").upper()
        fmt = "long" if self.shape(job_id) == "long" else "short"

        def fn(metrics: StageMetrics) -> dict:
            from . import visual_data
            metrics.device = "cpu"
            ev = self.current_evidence(job_id)
            args = (sc, fmt, w, job.topic, ref.get("topic_id", ""), job.date or "",
                    self.s.fivew.brand, self.s.fivew.slogan)
            vd = visual_data.build(sc, ev, w)
            shots: dict = {}
            if self.uses_photos(job_id):
                from . import photos
                if search and (ready := self.prepared(job_id)):
                    prepared.add_photos(self.s, self.studio.db, p, sc, ready, fmt,
                                        self._progress)
                entries = photos.pick(self.s, self.studio.db, p, sc, self._plain_types(job_id),
                                      self._article_photos(job_id) if search else [],
                                      self._photo_names(job_id), progress=self._progress,
                                      search=search, subject=self._subject(job_id))
                props, shots = photos.images(self.s, self.studio.db, entries)
                vd = visual_data.build(sc, ev, w, images=props)
            write_json(p.root / "visual_data.json", vd)  # provenance of every data scene
            plan = plan_scenes(*args, data=vd["scenes"], hook=self._hook(job_id),
                               answer=str(sc.provider_meta.get("answer_given") or ""))
            if shots:
                plan.disclosure.reason = "Narration is a synthetic (text-to-speech) voice; " \
                    "visuals are original programmatic graphics and credited real photos"
            write_json(p.root / "scene_plan.json", plan.model_dump())
            m = assets_mod.animated_manifest(self.s, p, sc, plan, shots)
            return {"scenes": [(a.scene_id, a.template) for a in m.scenes],
                    "photos": sum(a.kind == "image" for a in m.scenes),
                    "plan": "scene_plan.json"}

        return self._run_stage(job_id, "assets", self.assets_input_hash(job_id), fn,
                               lambda: self.assets_output_hash(job_id))

    def _hook(self, job_id: str) -> str:
        """The opening text of a video in the current style: the first sentence the voice
        says, so screen and voice tell one hook (the title when that sentence is too long)."""
        import re

        from . import titles
        if not self._stored_options(job_id).get("style"):
            return ""
        scenes = self.require_script(job_id).scenes
        said = re.split(r"(?<=[.!?])\s+", scenes[0].narration.strip())[0] if scenes else ""
        if len(said.split()) >= 3 and len(said) <= 100:
            return said
        t = titles.load(self.paths(job_id).root)
        return str(t["selected"]) if t else ""

    def _plain_types(self, job_id: str) -> dict[str, str]:
        """Scene types of the plan without photos (which scenes a photo may replace)."""
        from . import visual_data
        from .scene_plan import plan_scenes
        sc, job = self.require_script(job_id), self.studio.job_input(job_id)
        w = str(((job.calendar_ref or {}).get("extra") or {}).get("W") or "WHY").upper()
        data = visual_data.build(sc, self.current_evidence(job_id), w)["scenes"]
        return {x.scene_id: x.type for x in plan_scenes(sc, "long", w, job.topic,
                                                        data=data).scenes}

    def _subject(self, job_id: str) -> str:
        """The calendar subject of a 5WKnow video ("tropical rainforests"), else ""."""
        ref = self.studio.job_input(job_id).calendar_ref or {}
        return str((ref.get("extra") or {}).get("Subject") or "")

    def _photo_names(self, job_id: str) -> list[str]:
        from .photos import vocabulary
        titles = [s.title.removesuffix(" (Wikipedia)") for s in self.research(job_id).sources
                  if s.url and "wikipedia.org" in str(s.url)]
        return vocabulary(self.require_script(job_id), titles)

    def _article_photos(self, job_id: str) -> list:
        """Free photos of the job's Wikipedia sources (framed prints may be small)."""
        from .photos import MIN_SIDE
        from .providers import commons
        out = []
        for src in self.research(job_id).sources:
            if src.url and "wikipedia.org/wiki/" in str(src.url):
                try:
                    out += commons.article_photos(str(src.url), self.s.visuals.commons_licenses,
                                                  MIN_SIDE, 0)
                except (FacelessError, OSError) as e:
                    log.info("photos of %s: %s", src.url, e)
        return out

    def photo_change(self, job_id: str, scene_id: str, action: str, **kw: Any) -> AssetManifest:
        """One owner action on a photo scene, then the scenes are planned again."""
        from . import photos
        if not self.uses_photos(job_id):
            raise GateError("real photos are off for this video")
        need = action in ("photo", "search")
        photos.change(self.s, self.studio.db, self.paths(job_id), self.require_script(job_id),
                      scene_id, self._plain_types(job_id),
                      self._article_photos(job_id) if need else [],
                      self._photo_names(job_id), action, subject=self._subject(job_id), **kw)
        self._animated_assets(job_id, search=False)  # only this scene changes
        m = self.manifest(job_id)
        assert m
        return m

    def repick_pictures(self, job_id: str) -> StageOutcome:
        """Pick automatic pictures again; the owner's own choices are kept."""
        if self.uses_photos(job_id):
            from . import photos
            photos.drop_automatic(self.paths(job_id))
        return self.assets(job_id, rebuild=False)

    def _record_manual_assets(self, job_id: str, action: str) -> None:
        now = utcnow()
        self.studio.record_stage(job_id, "assets", "ok", now, 0.0,
                                 self.assets_input_hash(job_id), self.assets_output_hash(job_id),
                                 {"device": "none"}, [], {"manual": action})
        self.refresh(job_id, f"assets: {action}")

    def replace_asset(self, job_id: str, scene_id: str, library_id: str | None = None,
                      procedural: bool = False, overlay: str | None = None) -> AssetManifest:
        if not self.stage_fresh(job_id, "assets"):
            raise GateError("assets are missing or stale", hint=f"faceless assets {job_id}")
        sc = self.require_script(job_id)
        m = assets_mod.replace_scene_asset(self.s, self.studio.db, self.paths(job_id), sc,
                                           scene_id, library_id, procedural, overlay)
        self._record_manual_assets(job_id, f"replace {scene_id}")
        return m

    def scene_picture(self, job_id: str, scene_id: str, action: str,
                      upload: Path | None = None, comfy_transport: Any = None,
                      query: str = "") -> AssetManifest:
        """Another photo/clip, a search with your words, a new AI image, or your own
        upload for one scene."""
        if self.manifest(job_id) is None:
            raise GateError("no pictures yet", hint="run the Pictures step first")
        if self.uses_photos(job_id):
            return self.photo_change(job_id, scene_id, action, query=query, upload=upload)
        sc = self.require_script(job_id)
        m = assets_mod.scene_action(self.s, self.studio.db, self.paths(job_id), sc, scene_id,
                                    action, self.studio.job_input(job_id).topic, upload,
                                    comfy_transport, query)
        self._record_manual_assets(job_id, f"{action} {scene_id}")
        return m

    def set_music(self, job_id: str, library_id: str | None) -> AssetManifest:
        if not self.stage_fresh(job_id, "assets"):
            raise GateError("assets are missing or stale", hint=f"faceless assets {job_id}")
        m = assets_mod.set_music(self.s, self.studio.db, self.paths(job_id), library_id)
        self._record_manual_assets(job_id, f"music {library_id}")
        return m

    def set_rights(self, job_id: str, scene_ids: list[str] | None, status) -> AssetManifest:
        if not self.stage_fresh(job_id, "assets"):
            raise GateError("assets are missing or stale", hint=f"faceless assets {job_id}")
        m = assets_mod.set_rights(self.paths(job_id), scene_ids, status)
        self._record_manual_assets(job_id, f"rights {status.value} {scene_ids or 'all'}")
        return m

    def asset_review(self, job_id: str) -> dict:
        m = self.manifest(job_id)
        if m is None:
            raise GateError("no assets yet", hint=f"faceless assets {job_id}")
        sc = self.require_script(job_id)
        return {"manifest": m, "problems": assets_mod.asset_problems(self.paths(job_id), m, sc),
                "fresh": self.stage_fresh(job_id, "assets"),
                "approved": self.approval_valid(job_id, "assets")}

    def approve_assets(self, job_id: str, reviewer: str | None = None, notes: str = "") -> str:
        rv = self.asset_review(job_id)
        if not rv["fresh"]:
            raise GateError("assets are stale (script changed)", hint=f"faceless assets {job_id}")
        if rv["problems"]:
            raise GateError("asset review has open problems:\n  - " +
                            "\n  - ".join(rv["problems"]),
                            hint=f"faceless review-assets {job_id} --confirm SCENE_IDS")
        h = self.assets_output_hash(job_id)
        assert h
        self.studio.approve(job_id, "assets", h, reviewer, notes,
                            {"scenes": [(a.scene_id, a.license, a.provider)
                                        for a in rv["manifest"].scenes]})
        self.refresh(job_id, "assets approved")
        return h

    # ===================================================== M5: subtitles
    def subtitles(self, job_id: str, approximate: bool = False, model: str | None = None
                  ) -> StageOutcome:
        if not self.stage_fresh(job_id, "voice"):
            raise GateError("narration is missing or stale", hint=f"faceless voice {job_id}")
        sc = self.require_script(job_id)
        vt = self.timing(job_id)
        assert vt
        p = self.paths(job_id)
        cfg = self.s.subtitles

        def fn(metrics: StageMetrics) -> dict:
            metrics.device = cfg.device
            details: dict[str, Any] = {}
            if approximate:
                words = subtitles.approximate_words(sc, vt)
                track_kw: dict[str, Any] = {"source": "approximate", "approximate": True}
                metrics.fallbacks.append("approximate timing (needs review)")
            else:
                name = model or cfg.model
                try:
                    heard, used = subtitles.transcribe(p.narration, cfg, name, sc.title)
                except (GpuOutOfMemory, MemoryError, RuntimeError) as e:
                    if name == cfg.fallback_model:
                        raise
                    log.warning("Whisper %s failed (%s); retrying with %s", name, e,
                                cfg.fallback_model)
                    metrics.fallbacks.append(f"whisper {cfg.fallback_model} after: {e}")
                    heard, used = subtitles.transcribe(p.narration, cfg, cfg.fallback_model,
                                                       sc.title)
                write_json(p.captions_dir / "transcript.json",
                           [w.model_dump() for w in heard])
                # the closing line is shown on the end card, not as captions
                said = [w for w in heard if vt.outro_start is None or
                        w.start < vt.outro_start - 0.1]
                words, ratio, div = subtitles.align(sc.narration, said)
                track_kw = {"source": "whisper", "model": used, "divergence_ratio": ratio,
                            "divergences": div[:50]}
                details.update({"model": used, "divergence_ratio": ratio,
                                "divergences": len(div)})
            write_json(p.words, [w.model_dump() for w in words])
            caps = subtitles.chunk_words(words, cfg)
            problems = subtitles.validate_captions(caps, vt.duration, cfg)
            if problems:
                raise ValidationFailed("caption timing problems: " + "; ".join(problems[:5]))
            en_track = CaptionTrack(captions=caps, **track_kw)
            lang = self.job_options(job_id)["subtitles"].lower()
            self._progress("Timing the subtitles", 1, 2)
            if lang in ("en", "none"):
                track = en_track.model_copy(update={"burn": lang != "none"})
            else:
                # English captions are kept as captions.en.srt; the burned track is a
                # sentence-level translation timed to the English narration.
                write_json(p.captions_dir / "captions.en.json", en_track.model_dump())
                atomic_write_text(p.captions_dir / "captions.en.srt",
                                  subtitles.to_srt(en_track.captions))
                sents = subtitles.sentences_from_words(words)
                translated, model_used, cached = self._translate(
                    [t for t, _s, _e in sents], lang, metrics)
                caps = subtitles.chunk_translated(sents, translated, cfg)
                problems = subtitles.validate_captions(caps, vt.duration, cfg)
                if problems:
                    raise ValidationFailed("translated caption problems: " +
                                           "; ".join(problems[:5]))
                track = CaptionTrack(captions=caps, language=lang, translated_by=model_used,
                                     **track_kw)
                details.update({"language": lang, "translated_by": model_used,
                                "sentences": len(sents), "translation_cached": cached})
            self._save_track(job_id, track, sc)
            details.update({"captions": len(caps), "source": track.source})
            return details

        return self._run_stage(job_id, "subtitles", self.subtitles_input_hash(job_id), fn,
                               lambda: self.subtitles_output_hash(job_id))

    def _translate(self, sentences: list[str], lang: str, metrics: StageMetrics
                   ) -> tuple[list[str], str, bool]:
        """Translate caption sentences with the local LLM, cached by content."""
        from .providers.llm import OllamaScriptProvider
        cfg = self.s.llm.model_copy(update={"model": self.s.subtitles.translate_model or
                                            self.s.llm.model})
        key = hash_obj({"s": sentences, "lang": lang, "model": cfg.model, "v": 2})
        cache = self.s.cache_dir / "translate" / f"{key}.json"
        if cache.is_file():
            return read_json(cache), cfg.model, True
        prov = OllamaScriptProvider(cfg, self.s.resources, self.s.locks_dir)
        out = prov.translate(sentences, lang, metrics)
        write_json(cache, out)
        return out, cfg.model, False

    def _save_track(self, job_id: str, track: CaptionTrack, sc: Script) -> None:
        p = self.paths(job_id)
        keywords = {subtitles.norm_token(w) for s in sc.scenes for w in s.overlay.split()
                    if len(w) > 3}
        write_json(p.captions_json, track.model_dump())
        words = [Word(**w) for w in read_json(p.words)] if p.words.is_file() else None
        subtitles.write_tracks(track, p.srt, p.ass, self.s.subtitles, self.s.render.width,
                               self.s.render.height, keywords, words)

    def _caption_events(self, job_id: str, track: CaptionTrack | None) -> list[dict]:
        """Caption words with their frames, for the Remotion renderer."""
        from . import remotion
        if track is None or not track.burn:
            return []
        p = self.paths(job_id)
        words = [Word(**w) for w in read_json(p.words)] \
            if p.words.is_file() and track.language == "en" else None
        return remotion.caption_events(track.captions, words, self.s.render.fps,
                                       highlight=self.s.subtitles.style == "words")

    def import_captions(self, job_id: str, srt_file: Path) -> CaptionTrack:
        if not self.stage_fresh(job_id, "voice"):
            raise GateError("narration is missing or stale", hint=f"faceless voice {job_id}")
        vt = self.timing(job_id)
        sc = self.require_script(job_id)
        assert vt
        caps = subtitles.parse_srt(user_file(srt_file).read_text(encoding="utf-8"))
        problems = subtitles.validate_captions(caps, vt.duration, self.s.subtitles)
        if problems:
            raise ValidationFailed("imported captions invalid:\n  - " + "\n  - ".join(problems))
        prev = self.captions(job_id)
        track = CaptionTrack(source="imported", model=prev.model if prev else "",
                             language=prev.language if prev else "en",
                             translated_by=prev.translated_by if prev else "",
                             reviewed=True, captions=caps)
        self._save_track(job_id, track, sc)
        self._record_manual_subtitles(job_id, "import")
        return track

    def mark_captions_reviewed(self, job_id: str) -> CaptionTrack:
        if not self.stage_fresh(job_id, "subtitles"):
            raise GateError("captions are missing or stale", hint=f"faceless subtitles {job_id}")
        track = self.captions(job_id)
        assert track
        track.reviewed = True
        self._save_track(job_id, track, self.require_script(job_id))
        self._record_manual_subtitles(job_id, "mark-reviewed")
        return track

    def _record_manual_subtitles(self, job_id: str, action: str) -> None:
        self.studio.record_stage(job_id, "subtitles", "ok", utcnow(), 0.0,
                                 self.subtitles_input_hash(job_id),
                                 self.subtitles_output_hash(job_id), {"device": "none"}, [],
                                 {"manual": action})
        self.refresh(job_id, f"captions {action}")

    # ======================================================== M5: render
    def render(self, job_id: str, preview: bool = False, dry_run: bool = False,
               encoder: str | None = None) -> StageOutcome | dict:
        p = self.paths(job_id)
        sc = self.require_script(job_id)
        if not self.stage_fresh(job_id, "voice"):
            raise GateError("narration is missing or stale", hint=f"faceless voice {job_id}")
        if not self.stage_fresh(job_id, "assets"):
            raise GateError("assets are missing or stale", hint=f"faceless assets {job_id}")
        subs_ok = self.stage_fresh(job_id, "subtitles")
        if not preview:
            if not self.approval_valid(job_id, "assets"):
                raise GateError("assets are not approved",
                                hint=f"faceless review-assets {job_id} (preview with "
                                f"'faceless render {job_id} --preview')")
            if not subs_ok:
                raise GateError("captions are missing or stale",
                                hint=f"faceless subtitles {job_id}")
        vt = self.timing(job_id)
        m = self.manifest(job_id)
        assert vt and m
        tr = self.captions(job_id) if subs_ok else None
        ass = p.ass if subs_ok and tr is not None and tr.burn else None
        if dry_run:
            return render.render_job(self.s, p, sc, vt, m, ass, preview, dry_run=True,
                                     force_encoder=encoder)
        stage = "preview" if preview else "render"
        in_hash = self.render_input_hash(job_id, preview)
        from .storage import require_space
        require_space(self.s, self.s.studio.long_job_gb if self.shape(job_id) == "long"
                      else self.s.studio.short_job_gb, f"rendering {job_id}")

        def fn(metrics: StageMetrics) -> dict:
            # One render at a time across processes and batch workers.
            with file_lock(self.s.locks_dir, "render", f"render:{job_id}",
                           self.s.resources.gpu_lock_timeout_s):
                details = render.render_job(self.s, p, sc, vt, m, ass, preview,
                                            force_encoder=encoder, progress=self._progress,
                                            captions=self._caption_events(job_id, tr),
                                            look=self.look(job_id))
            metrics.device = "nvenc" if details["encoder"] == "h264_nvenc" else "cpu"
            metrics.fallbacks += details.get("fallbacks", [])
            out = p.preview if preview else p.final
            self._progress("Checking the video", 1, 1)
            val = quality.validate_video(out, vt.duration, self.s.render, preview=preview,
                                         gate=self.s.duration_gate())
            write_json(p.render_dir / ("validation.preview.json" if preview
                                       else "validation.json"), val)
            details["validation_ok"] = val["ok"]
            details.pop("commands", None)
            render.save_render_details(p, details)
            if not val["ok"]:
                bad = [f"{c['name']}: {c['detail']}" for c in val["checks"]
                       if c["required"] and not c["ok"]]
                raise ValidationFailed("rendered file failed validation: " + "; ".join(bad))
            return details

        return self._run_stage(job_id, stage, in_hash, fn,
                               lambda: self.render_output_hash(job_id, preview))

    # ==================================================== M6: review/export
    def final_checklist(self, job_id: str) -> list[dict]:
        p = self.paths(job_id)
        items: list[dict] = []

        def add(name: str, ok: bool, detail: str = "", required: bool = True) -> None:
            items.append({"check": name, "ok": bool(ok), "detail": detail,
                          "required": required})

        add("script approved (unchanged since)", self.approval_valid(job_id, "script"))
        appr = self.studio.latest_approval(job_id, "script")
        flagged = (appr or {}).get("checklist", {}).get("flagged_claims_acknowledged", [])
        add("flagged claims were fact-checked by a human", True,
            f"{len(flagged)} acknowledged at script approval" if flagged else "none flagged",
            required=False)
        rp = research.research_problems(self.research(job_id))
        add("research complete", not rp, "; ".join(rp[:4]) or "ok", required=False)
        if self.topic_id(job_id):  # 5WKnow: evidence gate (V2 §9.2), current for this script
            ev = self.evidence_state(job_id)
            add("evidence verified (or accepted by the owner) for the current script",
                ev["status"] in ("verified", "accepted"),
                ev["status"] + (": " + "; ".join(ev["problems"][:2]) if ev["problems"] else ""))
        add("narration current", self.stage_fresh(job_id, "voice"))
        vt = self.timing(job_id)
        add("narration is production voice (not demo)", bool(vt and not vt.demo),
            vt.provider if vt else "none")
        add("assets approved (rights confirmed)", self.approval_valid(job_id, "assets"))
        add("captions current", self.stage_fresh(job_id, "subtitles"))
        tr = self.captions(job_id)
        needs_review = bool(tr and (tr.approximate or (tr.divergence_ratio is not None and
                                                        tr.divergence_ratio <
                                                        self.s.subtitles.divergence_ratio_warn)))
        if tr and not tr.burn:
            add("subtitles", True, "no subtitles burned in (your choice)", required=False)
        add("captions reviewed where required", bool(tr) and (not needs_review or tr.reviewed),
            "approximate or divergent timing requires 'faceless subtitles JOB --mark-reviewed'"
            if needs_review and not (tr and tr.reviewed) else
            (f"divergence ratio {tr.divergence_ratio}" if tr and tr.divergence_ratio else "ok"))
        if tr and tr.translated_by:
            add(f"machine-translated captions ({tr.language}) read while watching", True,
                f"translated by {tr.translated_by}; fix wording in the Captions tab",
                required=False)
        add("final render current", self.stage_fresh(job_id, "render"))
        val = read_json(p.validation) if p.validation.is_file() else None
        add("technical validation passed", bool(val and val["ok"]))
        if val:
            dur = val.get("duration", 0)
            gate = self.s.duration_gate()
            add("duration within the publishing gate", gate.ok(dur),
                f"{dur:.1f}s (must be {gate.describe()})")
        add("cover exists", (p.render_dir / "cover.png").is_file())
        return items

    def review(self, job_id: str) -> dict:
        p = self.paths(job_id)
        sc = self.script(job_id)
        m = self.manifest(job_id)
        return {
            "job": self.studio.get_job(job_id), "title": sc.title if sc else None,
            "checklist": self.final_checklist(job_id),
            "assets": [a.model_dump(mode="json") for a in m.scenes] if m else [],
            "files": {"final": str(p.final), "preview": str(p.preview),
                      "cover": str(p.render_dir / "cover.png"), "srt": str(p.srt),
                      "script_review": str(p.review_dir / "script_review.md")},
            "approved": self.approval_valid(job_id, "final"),
        }

    def approve_final(self, job_id: str, reviewer: str | None = None, notes: str = "",
                      accept: tuple[str, ...] = ()) -> str:
        """``accept``: open checks the owner accepts with this approval (recorded)."""
        items = self.final_checklist(job_id)
        for i in items:
            if i["check"] in accept and not i["ok"]:
                i.update(required=False, accepted=True)
        failed = [f"{i['check']} ({i['detail']})" if i["detail"] else i["check"]
                  for i in items if i["required"] and not i["ok"]]
        if failed:
            raise GateError("final approval blocked:\n  - " + "\n  - ".join(failed))
        h = self.final_approval_hash(job_id)
        assert h
        p = self.paths(job_id)
        self.studio.approve(job_id, "final", h, reviewer, notes, {
            "checklist": items, "final_sha256": sha256_file(p.final),
            "srt_sha256": sha256_file(p.srt)})
        self.refresh(job_id, "final approved")
        return h

    def export(self, job_id: str) -> StageOutcome:
        from .export import build_export
        if not self.approval_valid(job_id, "final"):
            raise GateError("final video is not approved (or changed since approval)",
                            hint=f"faceless review {job_id}; faceless approve-final {job_id}")
        p = self.paths(job_id)
        job = self.studio.job_input(job_id)
        sc, vt, m = self.require_script(job_id), self.timing(job_id), self.manifest(job_id)
        assert vt and m
        val = read_json(p.validation)
        details = read_json(p.render_dir / "render.json")

        def fn(metrics: StageMetrics) -> dict:
            metrics.device = "none"
            if not (p.root / "thumbnails" / "thumbnail.jpg").is_file():
                try:  # 5WKnow thumbnails; without them the export makes one from the cover
                    self.thumbnails(job_id)
                except Exception as e:  # noqa: BLE001 (Remotion missing, render error)
                    metrics.fallbacks.append(f"thumbnails: {str(e)[:200]}")
            return build_export(self.s, p, job, sc, self.research(job_id), m, vt, val,
                                self.studio.approvals(job_id), self.studio.stage_runs(job_id),
                                details)

        return self._run_stage(job_id, "export", self.final_approval_hash(job_id), fn,
                               lambda: self.export_output_hash(job_id))

    # ================================================== resume / advance
    def next_gate(self, job_id: str) -> Gate:
        self.refresh(job_id)
        st = self.effective_state(job_id)
        j = job_id
        if st == JobState.DRAFT:
            if self.paths(j).research.is_file() and not self.research(j).sources:
                return Gate(j, st, "no research found for this topic: add source URLs in "
                            "the calendar's research column (or with 'faceless research "
                            "add-source')", f"faceless research add-source {j} …")
            return Gate(j, st, "needs a script", f"faceless resume {j}  (research + local LLM "
                        f"draft)  or  faceless draft {j} --script FILE")
        if st == JobState.RESEARCH_REVIEW:
            return Gate(j, st, "script awaits human review",
                        f"faceless review-script {j}; faceless approve-script {j}")
        if st == JobState.SCRIPT_APPROVED:
            if not self.stage_fresh(j, "voice"):
                return Gate(j, st, "narration needed", f"faceless voice {j}")
            if not self.stage_fresh(j, "assets"):
                return Gate(j, st, "assets needed", f"faceless assets {j}")
            return Gate(j, st, "assets await rights review",
                        f"faceless review-assets {j} --confirm-all --approve")
        if st == JobState.ASSETS_READY:
            if not self.stage_fresh(j, "subtitles"):
                return Gate(j, st, "captions needed", f"faceless subtitles {j}")
            return Gate(j, st, "render needed", f"faceless render {j}")
        if st == JobState.RENDERED:
            return Gate(j, st, "final video awaits human approval",
                        f"faceless review {j}; faceless approve-final {j}")
        if st == JobState.FINAL_APPROVED:
            return Gate(j, st, "export needed", f"faceless export {j}")
        return Gate(j, st, "exported; publish manually", "", done=True)

    def advance(self, job_id: str, on_step: Callable[[str], None] | None = None,
                stop_before_render: bool = False, auto_draft: bool = True) -> Gate:
        """Run automatic (non-review) stages until a human gate. Never approves anything.

        With ``auto_draft``, a job without a script gets research (calendar cell or
        Wikipedia) and a local-LLM draft, then stops at the script review gate.
        """
        friendly = {"research": "Reading the sources", "draft (local LLM)":
                    "Writing the script (local AI)", "voice": "Recording the narration",
                    "assets": "Finding pictures", "subtitles": "Timing the subtitles",
                    "render": "Rendering the video", "export": "Preparing the downloads"}

        def say(msg: str) -> None:
            self._progress(friendly.get(msg, msg), 0, 0)
            if on_step:
                on_step(msg)
        for _ in range(12):
            gate = self.next_gate(job_id)
            cmd = gate.next_command
            if gate.done:
                return gate
            if gate.state == JobState.DRAFT:
                if not auto_draft:
                    return gate
                rpath = self.paths(job_id).research
                if not rpath.is_file() or not self.research(job_id).sources:
                    say("research")
                    got = self.prepare_research(job_id, force=True)
                    if got and any(research.BUSY in x for x in got.details.get("log", [])) and \
                            not self.research(job_id).sources:
                        raise GateError(f"no script yet: {research.BUSY}")
                if not self.research(job_id).sources:
                    return Gate(job_id, JobState.DRAFT, "no research found for this topic: "
                                "add source URLs in the calendar's research column",
                                f"faceless research add-source {job_id} …; then faceless "
                                f"resume {job_id}")
                say("draft (local LLM)")
                self.draft(job_id, use_llm=True)
                continue
            if cmd.startswith(f"faceless voice {job_id}"):
                say("voice")
                self.voice(job_id)
            elif cmd.startswith(f"faceless assets {job_id}"):
                say("assets")
                self.assets(job_id)
            elif cmd.startswith(f"faceless subtitles {job_id}"):
                say("subtitles")
                self.subtitles(job_id)
            elif cmd.startswith(f"faceless render {job_id}"):
                if stop_before_render:
                    return gate
                say("render")
                self.render(job_id)
            elif cmd.startswith(f"faceless export {job_id}"):
                say("export")
                self.export(job_id)
            else:
                return gate
        return self.next_gate(job_id)


def find_job(studio: Studio, job_id: str) -> dict:
    try:
        return studio.get_job(job_id)
    except NotFoundError:
        rows = [r for r in studio.list_jobs() if r["id"].startswith(job_id)]
        if len(rows) == 1:
            return rows[0]
        raise


def copy_into_job(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(user_file(src), dest)
    return dest
