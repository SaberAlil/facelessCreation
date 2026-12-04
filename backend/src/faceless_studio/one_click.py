"""One click per video: every step runs by itself and the owner confirms the finished video.

``run`` takes a video from a topic to a rendered file. Steps the owner used to approve
(script, pictures) are recorded as approved by ``AUTO``: that says the checks below
passed, not that a person read them. It stops before the end only for something a person
must decide: no sources, facts that contradict each other, a script the model could not
get right, a picture missing or refused, a length outside the limits, a failed render.

``confirm`` is the owner's single decision, on the finished video: it covers the script,
the pictures and their licences, the captions, and the facts that two independent sources
did not confirm (listed next to the button). Contradicted facts still block. Nothing is
uploaded."""

from __future__ import annotations

import logging
from typing import Any

from . import titles
from .prepared import PROVIDER as PREPARED
from .schemas import JobState, RightsStatus
from .util import GateError, read_json

log = logging.getLogger("faceless")

AUTO = "auto"
MAX_REWRITES = 2
EVIDENCE = "evidence verified (or accepted by the owner) for the current script"
CAPTIONS = "captions reviewed where required"
CONFIRMABLE = (EVIDENCE, CAPTIONS)
REASON = "Confirmed with the finished video: the owner saw the list of facts that two " \
         "independent sources did not confirm and accepts them."


def conflicts(pl: Any, job_id: str) -> list[str]:
    """Claims that a source contradicts, for the current script."""
    rep = pl.current_evidence(job_id) or {}
    sc = pl.script(job_id)
    text = {c.id: c.text for c in sc.claims} if sc else {}
    return [text.get(c["claim_id"], c["claim_id"]) for c in rep.get("claims", [])
            if c["status"] == "conflicting"]


def _written_by_model(pl: Any, job_id: str) -> bool:
    """False as soon as a person edited or supplied the script: never overwritten then."""
    sc = pl.script(job_id)
    return bool(sc and sc.provider.startswith("ollama:") and "+edited" not in sc.provider)


def make_titles(pl: Any, job_id: str, force: bool = False) -> dict[str, Any]:
    sc, h = pl.require_script(job_id), pl.script_hash(job_id) or ""
    root = pl.paths(job_id).root
    old = titles.load(root)
    if old and old.get("script") == h and not force:
        return old
    from .thumbnails import job_inputs
    info = job_inputs(pl, job_id)
    return titles.generate(pl.s, root, sc, info["question"], info["subject"], info["context"],
                           pl.shape(job_id), script_hash=h)


def _script_gate(pl: Any, job_id: str, rewrites: int) -> bool:
    """Approve the script automatically; True when it was sent back to be rewritten."""
    def again(why: str, search_again: bool = False) -> bool:
        if rewrites < MAX_REWRITES and _written_by_model(pl, job_id):
            log.info("%s: script rewritten (%s)", job_id, why)
            write(pl, job_id, search_again)
            return True
        raise GateError(f"the script needs you: {why}",
                        hint="edit the script or press Rewrite with AI")

    report = pl.review_script(job_id)["report"]
    if report.errors:
        return again("; ".join(report.errors))
    sc = pl.require_script(job_id)
    if _written_by_model(pl, job_id) and sc.provider_meta.get("answers") is False and \
            rewrites < MAX_REWRITES:  # afterwards the owner sees a warning next to Confirm
        return again("it does not answer the question", search_again=rewrites == 0)
    if pl.topic_id(job_id):
        if pl.evidence_state(job_id)["status"] in ("missing", "stale"):
            pl._progress("Checking the facts", 0, 0)
            pl.evidence(job_id)
        bad = conflicts(pl, job_id)
        if bad and pl.evidence_state(job_id)["status"] != "accepted":
            return again("a source contradicts: " + "; ".join(bad[:3]))
    pl.approve_script(job_id, AUTO, acknowledge_flags=True,
                      notes="automatic (one click): not read by a person yet; the owner "
                      "confirms the finished video")
    return False


def _pictures_gate(pl: Any, job_id: str) -> None:
    m = pl.manifest(job_id)
    todo = [a.scene_id for a in (m.scenes if m else [])
            if a.kind != "missing" and a.rights == RightsStatus.UNREVIEWED]
    if todo:
        pl.set_rights(job_id, todo, RightsStatus.CONFIRMED)
    problems = pl.asset_review(job_id)["problems"]
    if problems:
        raise GateError("the pictures need you: " + "; ".join(problems[:3]),
                        hint="choose another picture for these scenes")
    pl.approve_assets(job_id, AUTO, "automatic (one click): free licences only; the owner "
                      "confirms the finished video")


def _thumbnails(pl: Any, job_id: str) -> None:
    p = pl.paths(job_id)
    thumbs = p.root / "thumbnails" / "thumbnails.json"
    if not thumbs.is_file() or thumbs.stat().st_mtime < p.script.stat().st_mtime:
        pl._progress("Making the thumbnails", 0, 0)
        try:
            pl.thumbnails(job_id)
        except Exception as e:  # noqa: BLE001 (Remotion missing, render error: not a blocker)
            log.warning("thumbnails for %s: %s", job_id, e)


def write(pl: Any, job_id: str, search_again: bool = False) -> None:
    """Script, titles and thumbnail hooks in one go while the model is loaded. Sources found
    before the web search existed (or that did not answer the question) are looked up again."""
    from .providers.llm import warm
    if search_again or not pl.searched(job_id):
        pl.refresh_research(job_id)
    with warm(pl.s.llm, pl.s.resources, pl.s.locks_dir):
        pl._progress("Writing the script", 0, 0)
        pl.draft(job_id, use_llm=True)
        _titles(pl, job_id)


def _titles(pl: Any, job_id: str) -> None:
    pl._progress("Writing the titles", 0, 0)
    make_titles(pl, job_id)
    pl.write_hooks(job_id)


def _free_model(pl: Any) -> None:
    """The local model leaves memory before the voice and the render: with all three loaded a
    long video ran the machine out of memory. Nothing happens when it is not loaded."""
    from .providers.llm import OllamaScriptProvider
    try:
        OllamaScriptProvider(pl.s.llm, pl.s.resources, pl.s.locks_dir).unload(wait_s=5)
    except Exception as e:  # noqa: BLE001 (Ollama not reachable: nothing to free)
        log.debug("unload before voice/render: %s", e)


def _record_and_draw(pl: Any, job_id: str) -> None:
    """Voice and subtitles beside titles and pictures: neither needs the other."""
    from .pipeline import side_by_side
    _free_model(pl)

    def sound() -> None:
        if not pl.stage_fresh(job_id, "voice"):
            pl._progress("Recording the narration", 0, 0)
            pl.voice(job_id)
        if not pl.stage_fresh(job_id, "subtitles"):
            pl.subtitles(job_id)

    def pictures() -> None:
        make_titles(pl, job_id)
        if not pl.stage_fresh(job_id, "assets"):
            pl.assets(job_id)
    side_by_side(sound, pictures)


def _finish(pl: Any, job_id: str) -> None:
    """Thumbnails and the technical checks, so everything is there to confirm."""
    from . import qa
    _thumbnails(pl, job_id)
    pl._progress("Checking the video", 0, 0)
    qa.build(pl, job_id, deep=True)


def run(pl: Any, job_id: str) -> Any:
    """Everything up to the finished video; returns the gate it stopped at."""
    pl.adopt_style(job_id)
    from .pipeline import side_by_side
    rewrites = 0
    for _ in range(14):
        try:
            st = pl.next_gate(job_id).state
            if st == JobState.DRAFT and pl.research(job_id).sources:
                if pl.draft_prepared(job_id):
                    _titles(pl, job_id)
                else:
                    write(pl, job_id)
                continue
            if st == JobState.SCRIPT_APPROVED:
                _record_and_draw(pl, job_id)
            if st == JobState.ASSETS_READY and pl.stage_fresh(job_id, "subtitles") and \
                    not pl.stage_fresh(job_id, "render"):
                # the thumbnails are drawn while the video renders
                _free_model(pl)
                side_by_side(lambda: pl.render(job_id), lambda: _thumbnails(pl, job_id))
            gate = pl.advance(job_id, stop_before_render=False)
        except GateError as e:
            # the narration came out too long or too short for the limits: write it again
            if str(e).startswith("narration is ") and rewrites < MAX_REWRITES and \
                    _written_by_model(pl, job_id):
                rewrites += 1
                write(pl, job_id)
                continue
            raise
        st = gate.state
        if gate.done:
            return gate
        if st == JobState.DRAFT:
            raise GateError("no script: Wikipedia has no article for this topic's subject. "
                            "Press Make the video to look again, or change the question on "
                            "the Topics page", hint=gate.next_command)
        if st == JobState.RESEARCH_REVIEW:
            rewrites += _script_gate(pl, job_id, rewrites)
        elif st == JobState.SCRIPT_APPROVED:
            _pictures_gate(pl, job_id)
        elif st == JobState.RENDERED:
            _finish(pl, job_id)
            return pl.next_gate(job_id)
        else:
            return gate
    return pl.next_gate(job_id)


def view(pl: Any, job_id: str) -> dict[str, Any]:
    """Everything the owner sees before confirming."""
    items = pl.final_checklist(job_id)
    open_items = [i for i in items if i["required"] and not i["ok"]]
    bad = conflicts(pl, job_id)
    blocking = [i for i in open_items if i["check"] not in CONFIRMABLE]
    if bad and not pl.approval_valid(job_id, "evidence"):
        blocking.append({"check": "a source contradicts the script", "ok": False,
                         "required": True, "detail": "; ".join(bad[:3])})
    sc = pl.script(job_id)
    ev = pl.current_evidence(job_id) or {}
    src = {s.id: s for s in pl.research(job_id).sources}
    status = {c["claim_id"]: c["status"] for c in ev.get("claims", [])}
    rank = {"conflicting": 0, "unsupported": 1, "single_source": 2}
    claims = sorted(({"id": c.id, "text": c.text, "status": status.get(c.id, "unchecked"),
                      "sources": [{"title": src[i].title, "url": str(src[i].url or "")}
                                  for i in c.source_ids if i in src]}
                     for c in (sc.claims if sc else [])),
                    key=lambda c: rank.get(c["status"], 3))
    root = pl.paths(job_id).root
    qa_file, thumb_file = root / "qa.json", root / "thumbnails" / "thumbnails.json"
    warnings = [i["check"] + (f": {i['detail']}" if i["detail"] else "")
                for i in open_items if i["check"] == CAPTIONS]
    meta = sc.provider_meta if sc and _written_by_model(pl, job_id) else {}
    told = sc.provider_meta if sc and sc.provider == PREPARED else meta
    if meta.get("answers") is False:
        warnings.insert(0, "The script may not answer its question: read the answer below, or "
                        "press Rewrite with AI in the Script step.")
    if qa_file.is_file():
        warnings += [f"{c['name']}: {c['detail']}" for c in read_json(qa_file).get("checks", [])
                     if c["status"] == "fail" and c["level"] == "hard"
                     and c["group"] in ("visual", "audio", "technical")
                     and "approved" not in c["name"] and "current" not in c["name"]]
    m = pl.manifest(job_id)
    photos = [{"scene": a.scene_id, "credit": a.attribution or a.creator}
              for a in (m.scenes if m else []) if a.kind == "image"]
    state = pl.effective_state(job_id)
    thumbs = [c["file"] for c in read_json(thumb_file).get("candidates", []) if c.get("valid")] \
        if thumb_file.is_file() else []
    return {"ready": state == JobState.RENDERED and not blocking, "state": state.value,
            "approved": pl.approval_valid(job_id, "final"), "blocking": blocking,
            "question": pl.studio.job_input(job_id).topic, "answer": told.get("answer_given", ""),
            "warnings": list(dict.fromkeys(warnings)), "claims": claims, "photos": photos,
            "doubtful": sum(c["status"] not in ("verified", "primary") for c in claims),
            "titles": titles.load(root) or {"candidates": [], "selected": sc.title if sc else ""},
            "thumbnails": thumbs, "thumbnail": _chosen(root)}


def _chosen(root: Any) -> dict[str, str]:
    f = root / "thumbnails" / "thumbnails.json"
    if not f.is_file():
        return {"h": "", "v": ""}
    d = read_json(f)
    return {"h": d.get("chosen") or "", "v": d.get("chosen_vertical") or ""}


def confirm(pl: Any, job_id: str, reviewer: str, notes: str = "") -> str:
    """The owner's one decision. Raises GateError when something still blocks it."""
    if pl.topic_id(job_id) and pl.evidence_state(job_id)["status"] in ("missing", "stale"):
        pl.evidence(job_id)
    v = view(pl, job_id)
    if v["blocking"]:
        raise GateError("not ready to confirm:\n  - " + "\n  - ".join(
            i["check"] + (f" ({i['detail']})" if i["detail"] else "") for i in v["blocking"]))
    if pl.topic_id(job_id) and pl.evidence_state(job_id)["status"] == "insufficient":
        pl.accept_evidence(job_id, REASON, reviewer)
    return pl.approve_final(job_id, reviewer, notes or "confirmed (one click)",
                            accept=(CAPTIONS,))
