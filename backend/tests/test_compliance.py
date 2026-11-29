"""Platform rules: AI labels, sensitive topics, variety between videos."""

from __future__ import annotations

from conftest import needs_ffmpeg

from faceless_studio import compliance, remotion
from faceless_studio.providers.llm import build_messages
from faceless_studio.schemas import AssetManifest, Research, SceneAsset


def _asset(sid: str, ai: bool) -> SceneAsset:
    return SceneAsset(scene_id=sid, kind="image", path="x", sha256="0", license="l",
                      commercial_use=True, provider="comfyui" if ai else "commons",
                      ai_generated=ai)


def test_ai_label_required_only_for_ai_images():
    real = AssetManifest(scenes=[_asset("s01", False), _asset("s02", False)])
    mixed = AssetManifest(scenes=[_asset("s01", False), _asset("s02", True)])
    assert compliance.ai_labels(real, synthetic_voice=False)["youtube"]["label"] == "not needed"
    assert compliance.ai_labels(real, synthetic_voice=True)["tiktok"]["label"] == "recommended"
    lab = compliance.ai_labels(mixed, synthetic_voice=True)
    assert {v["label"] for v in lab.values()} == {"required"}
    assert "s02" in lab["instagram"]["why"][0]
    assert "REQUIRED" in compliance.labels_text(lab)


def test_sensitive_topics_and_prompt_note():
    assert compliance.sensitive_topics("Why index funds beat stock picking for retirement") \
        == ["money"]
    assert compliance.sensitive_topics("Why IKEA uses winding showroom paths") == []
    assert "health" in compliance.sensitive_topics("Do vitamin supplements work?")
    msgs = build_messages("Should you invest in crypto?", Research(topic="t"), "Ch", 135, 165)
    assert "never present the narrator as an expert" in msgs[0]["content"]
    plain = build_messages("Why IKEA uses winding paths", Research(topic="t"), "Ch", 135, 165)
    assert "expert, doctor" not in plain[0]["content"]


def test_looks_rotate_and_never_repeat():
    seq: list[str] = []
    for _ in range(10):
        seq.append(compliance.pick_look(seq))
    assert all(a != b for a, b in zip(seq, seq[1:], strict=False))
    assert set(seq[:5]) == set(compliance.LOOKS)  # all looks used before any repeats
    assert compliance.pick_voice([], [], "af_heart") == "af_heart"
    assert compliance.pick_voice(["am_michael"], ["af_heart", "am_michael"], "x") == "af_heart"


def test_look_applied_to_remotion_plan(settings):
    look = compliance.LOOKS["bold"]
    a = _asset("s01", False)
    plan = remotion.build_plan(settings, [(a, "m.jpg", 3000, 4000, 0), (a, "m.jpg", 3000, 4000, 1)],
                               [60, 60], 120, [], [[(60, None)], [(60, None)]], [0, 0], look)
    assert plan["scenes"][1]["transition"] == look["transitions"][0]
    assert plan["captionStyle"]["accent"] == look["accent"]
    assert plan["captionStyle"]["uppercase"] is True


@needs_ffmpeg
def test_jobs_get_different_looks_and_export_labels(pipeline, short_script, research_file):
    j1 = pipeline.studio.create_job("First topic").id
    j2 = pipeline.studio.create_job("Second topic").id
    l1, l2 = pipeline.job_options(j1)["look"], pipeline.job_options(j2)["look"]
    assert l1 != l2 and pipeline.job_options(j1)["look"] == l1  # stable once chosen
    pipeline.set_job_options(j1, look="calm")
    assert pipeline.look(j1)["name"] == "calm"
