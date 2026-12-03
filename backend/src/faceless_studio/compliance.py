"""Platform rules for AI-assisted videos: AI labels, sensitive topics, variety.

Based on the platforms' own policy pages, read 29 Nov 2026:
- YouTube "Disclosing use of GenAI content" (support.google.com/youtube/answer/14328491):
  disclose content that "seems realistic" (realistic scenes that did not occur, altered
  real places, real people saying/doing things they did not). Not required for scripts,
  captions, editing, or clearly unrealistic content.
- TikTok Community Guidelines, Integrity & Authenticity (effective 24 Sep 2026): label
  "AI-generated or significantly edited content that shows realistic-looking scenes or
  people".
- Meta: "AI info" label when people disclose AI-generated content or it is detected.
- YouTube channel monetization policies (answer/1311392) and spam policy (answer/2801973):
  no "mass-produced, generic, repetitive" content; no AI persona presenting itself "as a
  human expert" on health, legal, finance or politics.

This is a checklist helper, not legal advice: the platforms change their rules.
"""

from __future__ import annotations

import re

from .schemas import AssetManifest

# ------------------------------------------------------------------ AI labels

PLATFORM_SETTINGS = {
    "youtube": "YouTube Studio → upload → Details → 'Altered or synthetic content' / "
               "'AI use': Yes",
    "tiktok": "TikTok → Post → More options → 'AI-generated content' toggle on",
    "instagram": "Instagram → New reel → Advanced settings → 'AI info' / 'Add AI label' on",
}


def ai_labels(manifest: AssetManifest, synthetic_voice: bool) -> dict:
    """Per platform: whether the AI label is required for this video, and why.

    Our AI images are photorealistic (SDXL "documentary photograph" style), so any AI image
    makes the label required. A synthetic narrator is not clearly covered by the rules;
    labelling is recommended."""
    ai_scenes = [a.scene_id for a in manifest.scenes if a.ai_generated]
    reasons = []
    if ai_scenes:
        reasons.append(f"realistic AI-generated images in scenes {', '.join(ai_scenes)}")
    out = {}
    for platform, setting in PLATFORM_SETTINGS.items():
        out[platform] = {
            "label": "required" if ai_scenes else
                     ("recommended" if synthetic_voice else "not needed"),
            "why": reasons or (["synthetic (text-to-speech) narration: not clearly covered "
                                "by the rules, labelling is the safe choice"]
                               if synthetic_voice else ["real photos only"]),
            "how": setting,
        }
    return out


def labels_text(labels: dict) -> str:
    lines = ["AI LABEL CHECKLIST (set this when you upload; nothing is uploaded for you)", ""]
    for platform, x in labels.items():
        lines.append(f"{platform.capitalize()}: {x['label'].upper()}")
        lines.append(f"  why: {'; '.join(x['why'])}")
        if x["label"] != "not needed":
            lines.append(f"  how: {x['how']}")
        lines.append("")
    lines.append("Never: realistic AI images of real people or real events presented as "
                 "real. Disclosure does not make misleading content allowed.")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------- sensitive topics

SENSITIVE = {
    "money": r"invest\w*|stock market|stocks?|crypto\w*|bitcoin|savings?|retire\w*|"
             r"pension|loan|mortgage|debt|credit card|tax(es)?|budgeting|interest rate|"
             r"inflation|trading|portfolio|personal finance",
    "health": r"health\w*|medic\w*|disease|symptom\w*|diet\w*|nutrition|vitamin\w*|"
              r"supplement\w*|weight loss|cancer|diabetes|mental health|anxiety|"
              r"depression|drug\w*|treatment|doctor|therapy|sleep disorder",
    "law": r"law(s|yer)?|legal\w*|lawsuit|court|contract|copyright|immigration|visa|"
           r"divorce",
    "politics": r"politic\w*|election\w*|vote|voting|government|president|parliament|"
                r"senat\w*|congress|political party|campaign"
}
_SENSITIVE_RE = {k: re.compile(rf"\b({v})\b", re.I) for k, v in SENSITIVE.items()}

DISCLAIMERS = {
    "money": "General information only, not financial advice.",
    "health": "General information only, not medical advice. Ask a doctor about your "
              "own situation.",
    "law": "General information only, not legal advice.",
    "politics": "This video explains; it does not tell you how to vote.",
}

PROMPT_NOTE = ("This topic touches {areas}. Explain it as general, educational information "
               "for a broad audience. Do not give personal advice, do not tell the viewer "
               "what to buy, take, sign or vote for, and never present the narrator as an "
               "expert, doctor, lawyer or adviser.")


def sensitive_topics(*texts: str) -> list[str]:
    """Areas (money, health, law, politics) a topic or script touches, by keyword."""
    text = " ".join(t for t in texts if t)
    return [k for k, rx in _SENSITIVE_RE.items() if rx.search(text)]


def prompt_note(topic: str) -> str:
    areas = sensitive_topics(topic)
    return PROMPT_NOTE.format(areas=", ".join(areas)) if areas else ""


# -------------------------------------------------------------------- variety

# Each video gets a different look so the channel does not read as one template
# (YouTube: no "mass-produced, generic, repetitive" content).
LOOKS: dict[str, dict] = {
    "punchy": {"label": "Punchy (whip and zoom, yellow words)",
               "transitions": ["whip", "zoom"], "accent": "#ffd700", "uppercase": False,
               "transition_s": 0.3},
    "clean": {"label": "Clean (slide and fade, cyan words)",
              "transitions": ["slide", "fade"], "accent": "#3ddcff", "uppercase": False,
              "transition_s": 0.4},
    "bold": {"label": "Bold (zoom and whip, green CAPITALS)",
             "transitions": ["zoom", "whip", "slide"], "accent": "#5cff7a", "uppercase": True,
             "transition_s": 0.3},
    "calm": {"label": "Calm documentary (fades, amber words)",
             "transitions": ["fade"], "accent": "#ffb347", "uppercase": False,
             "transition_s": 0.6},
    "pop": {"label": "Pop (slide and whip, pink CAPITALS)",
            "transitions": ["slide", "whip", "zoom"], "accent": "#ff5ca8", "uppercase": True,
            "transition_s": 0.3},
}


# Text colour of each 5W series (captions, key words, badge, thumbnail); the same values
# are in video/src/scenes.tsx ACCENT. All are ≥ 3:1 on the brand purple.
W_COLORS = {"WHO": "#FF8FB1", "WHAT": "#FFD43B", "WHERE": "#4DE38F", "WHEN": "#5CC8FF",
            "WHY": "#FF9F43"}


def pick_look(recent: list[str]) -> str:
    """The look used least among recent videos (ties: catalogue order), never the same as
    the previous video."""
    names = list(LOOKS)
    last = recent[-1] if recent else None
    counts = {n: recent.count(n) for n in names}
    return min((n for n in names if n != last), key=lambda n: (counts[n], names.index(n)))


def pick_voice(recent: list[str], voices: list[str], default: str) -> str:
    """Rotate through ``voices`` (empty = always the default voice)."""
    if not voices:
        return default
    last = recent[-1] if recent else None
    counts = {v: recent.count(v) for v in voices}
    pool = [v for v in voices if v != last] or voices
    return min(pool, key=lambda v: (counts[v], voices.index(v)))
