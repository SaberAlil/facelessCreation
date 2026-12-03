"""Automated thumbnails (5WKnow master prompt §17).

For a job: a short hook (2-4 words) from the verified script (local LLM with strict checks, or a
rule-based fallback), a programmatic hero illustration reused from the video's scene plan,
five Remotion templates (video/src/Thumbnail.tsx), three horizontal candidates (3840x2160)
and one vertical (2160x3840), JPG under 2 MB, automatic QA (size, format, headline rules,
contrast, small-preview legibility, logo, similarity to earlier thumbnails) and selection
of the strongest valid candidate. Alternatives are kept for later experiments; the chosen
template and an image hash go to data/thumbnails/history.json (variety, similarity checks,
and later analytics). No paid service, no stock photos, no generated faces.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
from pathlib import Path
from typing import Any

from . import remotion
from .config import Settings
from .research import _stem, bare_subject
from .scene_plan import _ICONS, ScenePlan, icons_in
from .schemas import Script
from .util import run, utcnow, write_json

log = logging.getLogger("faceless")

MAX_WORDS, MAX_CHARS = 4, 24  # a hook, read at a glance on a phone
H_SIZE, V_SIZE = (3840, 2160), (2160, 3840)
MAX_BYTES = 2 * 1024 * 1024
TEMPLATES = {1: "headline left, hero right", 2: "hero left, headline right",
             3: "full-background hero, headline overlay", 4: "comparison / split screen",
             5: "large central number or question"}
LAYOUT_WEIGHT = {1: 3, 2: 3, 4: 2, 5: 2, 3: 1}  # hero shown at full strength first
NAVY, PURPLE, WHITE, YELLOW = "#1D163D", "#4929DC", "#FFFFFF", "#FFD43B"
CLICKBAIT = {"shocking", "insane", "unbelievable", "crazy", "mindblowing", "mind-blowing",
             "destroyed", "exposed", "secret", "secrets", "nobody", "won't", "omg", "epic",
             "ultimate", "banned", "illegal", "terrifying", "scandal"}
# hook words a headline may add without them being in the script
HOOK_WORDS = {"the", "a", "an", "of", "in", "on", "to", "and", "or", "for", "how", "why",
              "who", "what", "where", "when", "is", "was", "are", "were", "did", "does",
              "meet", "inside", "behind", "first", "real", "story", "this", "that", "his",
              "her", "their", "it", "its", "man", "woman", "idea", "began", "begin", "start",
              "started", "really", "made", "make", "invented", "invent", "truth",
              # neutral framing words (explain, locate, frame the topic; claim nothing)
              "explained", "explain", "explains", "history", "science", "works", "work",
              "design", "designed", "trick", "tricks", "effect", "mind", "brain", "origin",
              "origins", "meaning", "you", "your", "we", "our", "us", "all", "about",
              "but", "not", "no", "so", "if", "has", "have", "had", "do", "can", "be", "by",
              "at", "from", "than", "too", "they", "them", "here", "there", "now",
              "then", "before", "after", "always", "never", "still", "only", "just", "even",
              "one", "every", "exactly", "actually", "wait", "ever", "since", "until",
              "answer", "question", "problem", "reason", "happened", "happens", "matter",
              "matters", "think", "know", "need", "needs", "better", "more", "less", "most",
              "why's", "what's", "that's", "it's", "isn't", "aren't", "didn't", "doesn't",
              "don't", "wasn't", "can't", "there's", "many", "hidden", "strange", "surprising"}
# labels, not hooks
DULL = re.compile(r"\b(explained|explains?|origin story|origins? of|introduction|overview|"
                  r"history of|guide to|inside the|the truth about|everything about)\b", re.I)


# ------------------------------------------------------------------ headline
def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", text)


def check_headline(text: str, script: Script, question: str, title: str,
                   slogan: str = "Five Questions. Five Answers. Every Day.",
                   context: str = "") -> list[str]:
    """Problems with a headline ([] = valid): a hook of 2-4 words, ≤ 24 characters, no
    clickbait, no label ("… Explained"), every content word and number from the
    script/question, not just the title again, no slogan, no publication date."""
    probs = []
    words = _words(text)
    if not 2 <= len(words) <= MAX_WORDS:
        probs.append(f"{len(words)} words (2-{MAX_WORDS})")
    if len(text) > MAX_CHARS:
        probs.append(f"{len(text)} characters (max {MAX_CHARS})")
    if DULL.search(text):
        probs.append("a label, not a hook")
    low = [w.lower().strip("'’") for w in words]
    bad = sorted(set(low) & CLICKBAIT)
    if bad:
        probs.append(f"clickbait words: {', '.join(bad)}")
    # ``context``: the topic's subject and area (e.g. "Consumer psychology")
    source = " ".join([question, title, script.title, script.narration, context,
                       *(c.text for c in script.claims)]).lower()
    src_stems = {_stem(w) for w in re.findall(r"[a-z0-9]+", source)}
    for w in low:
        if re.fullmatch(r"\d[\d,.]*", w):
            if w not in source:
                probs.append(f"number {w} is not in the script")
        elif w not in HOOK_WORDS and any(_stem(x) not in src_stems for x in re.findall(
                r"[a-z0-9]+", re.sub(r"['’]s$", "", w))):
            probs.append(f"'{w}' is not in the script")
    # complement the title, do not repeat it: most of the headline's words in the title
    # (or the question) = a near copy
    for ref in (title, question):
        ref_stems = {_stem(w.lower()) for w in _words(ref)}
        content = [w for w in low if w not in {"the", "a", "an", "of", "and"}]
        if content and sum(_stem(w) in ref_stems for w in content) / len(content) >= 0.75:
            probs.append("repeats the title")
            break
    if slogan.lower().rstrip(".") in text.lower():
        probs.append("contains the slogan")
    if re.search(r"\b20[2-9]\d-\d\d-\d\d\b", text):
        probs.append("contains a date")
    return probs


def fallback_headline(subject: str, category: str, question: str) -> tuple[str, list[str]]:
    """Rule-based headline: the subject, framed by its category."""
    return fallback_headlines(subject, category, question)[0]


def fallback_headlines(subject: str, category: str, question: str
                       ) -> list[tuple[str, list[str]]]:
    """Rule-based headlines (best first): the subject framed by neutral words, so at least
    one passes the rules and complements the title."""
    subj = bare_subject(re.sub(r"\([^)]*\)", "", subject))
    words = _words(subj)[:4]
    if not words:
        words = [w for w in _words(question) if w.lower() not in HOOK_WORDS][:3]
    name = " ".join(words)
    tc = " ".join(w[:1].upper() + w[1:] for w in words)
    out: list[tuple[str, list[str]]] = []
    if category == "WHO" and len(words) >= 2 and all(w[0].isupper() for w in words):
        out.append((f"Meet {name}", words[-1:]))
    # short hooks that are true of any topic; the title says which one
    out += {"WHO": [("Who Was First?", ["First"]), ("Who Really Did It?", ["Really"])],
            "WHEN": [("When, Exactly?", ["Exactly"]), ("Since When?", ["When"])],
            "WHERE": [("But Where?", ["Where"]), ("Where, Exactly?", ["Where"])],
            "WHY": [("But Why?", ["Why"]), ("There's A Reason", ["Reason"])],
            "WHAT": [("Wait, What?", ["What"]), ("So What Is It?", ["What"])],
            }.get(category, [])
    out.append((f"{tc}?", words[-1:]))
    return [(x, hl) for x, hl in out if len(x) <= MAX_CHARS] or [("But Why?", ["Why"])]


def number_hooks(script: Script) -> list[tuple[str, list[str]]]:
    """Large figures of the script as hooks ("42,000 Insect Species"): the number with the
    noun that follows it, as the script says it (without "different"/"distinct")."""
    out: list[tuple[str, list[str]]] = []
    for sc in script.scenes:
        for m in re.finditer(r"(?<![\w.,$€£])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(%| percent)?"
                             r"((?:\s+[A-Za-z’'-]+){1,4})", sc.narration):
            num, pct = m.group(1), "%" if m.group(2) else ""
            if not pct and (re.fullmatch(r"1\d{3}|20\d{2}", num) or
                            float(num.replace(",", "")) < 100):
                continue  # years and small counts hook nobody
            kept: list[str] = []
            for w in m.group(3).split():
                if w.lower() in ("different", "distinct"):
                    continue
                if w.lower() in _WEAK_END and not (w == "of" and pct and not kept) and \
                        kept != ["of"]:
                    break
                kept.append(w)
            kept = [w for w in kept if w.lower() not in ("all", "the")][:3]
            if not kept or kept[-1].lower() in _WEAK_END | {"years", "ago"}:
                continue
            text = " ".join([num + pct, *(w if w == "of" else w[:1].upper() + w[1:]
                                          for w in kept)])
            if (text, [num]) not in out:
                out.append((text, [num]))
    return sorted(out, key=lambda x: -float(x[1][0].replace(",", "")))[:3]


def hook_score(text: str, title: str) -> float:
    """How much a valid headline makes people curious: a question, a contrast or a figure
    beats a bare label; new words beat the title's."""
    words = [w.lower() for w in _words(text)]
    tension = {"why", "how", "not", "never", "only", "too", "can't", "isn't", "wasn't", "didn't",
               "don't", "doesn't", "before", "without", "no", "but", "still", "nobody", "wrong",
               "behind", "until", "than", "accident", "free", "always", "they", "you"}
    in_title = {_stem(w.lower()) for w in _words(title)}
    content = [w for w in words if w not in HOOK_WORDS]
    new = sum(_stem(w) not in in_title for w in content)
    s = 1.0 * ("?" in text) + 1.4 * any(w.replace("’", "'") in tension and _stem(w) not in in_title
                                        for w in words)
    # a figure needs the thing it counts; a year alone hooks nobody
    if (m := re.search(r"\d%|\d,\d|\d{3}", text)) and not re.match(r"(1\d|20)\d\d\b", text):
        s += 2.4 if re.search(r"[a-z]{3}", text[m.end():], re.I) and text[0].isdigit() else 0.3
    s += min(new, 2) * 0.8
    s += 0.4 * (len(words) in (2, 3)) - 2.0 * (words[-1] in _FLAT)
    return s - 1.0 * (not content)  # "But Why?" fits any video: only when nothing is better


_FLAT = {"truth", "mystery", "story", "strategy", "idea", "paper", "theory", "concept", "effect",
         "system", "method", "example", "topic", "research", "history", "density", "principle"}


_WEAK_END = {"of", "the", "a", "an", "and", "or", "in", "on", "to", "for", "with", "by", "at",
             "from", "that", "which", "are", "is", "was", "were", "have", "has", "as", "all",
             "different", "distinct", "its", "their", "per", "net", "each", "every", "also", "more",
             "types", "kinds", "forms", "times", "examples", "contains", "than", "other"}


def llm_headlines(s: Settings, script: Script, question: str, title: str
                  ) -> list[tuple[str, list[str]]]:
    """Eight hook proposals from the local LLM (empty if unavailable)."""
    from .providers.llm import OllamaScriptProvider
    schema = {"type": "object", "properties": {"headlines": {
        "type": "array", "minItems": 8, "maxItems": 8, "items": {
            "type": "object", "properties": {"text": {"type": "string"},
                                             "highlight": {"type": "string"}},
            "required": ["text", "highlight"]}}}, "required": ["headlines"]}
    facts = "\n".join(f"- {c.text}" for c in script.claims[:12])
    prompt = (
        "Write eight different YouTube thumbnail hooks for an educational video. A hook is 2 to "
        "4 short words, at most 24 characters: it opens a question in the viewer's mind, names "
        "a surprising fact, or states a contrast from the facts below. It is NOT a label or a "
        "topic name.\n"
        "Style (other videos, never copy them): 'It Never Closed', 'Built By Accident', "
        "'Too Big To Sink?', 'They Were Wrong', 'Only 12 Left', 'Older Than Rome?'.\n"
        "Bad: 'Public Goods Explained', 'Xerox PARC: GUI Research Origin', 'Impulse Shopping "
        "Psychology'.\n"
        "Variety: all eight different, not more than two with the same first word; at "
        "most three questions, the others short statements with a verb.\n"
        "Rules: true according to the facts, no exaggeration, no shocking/secret/insane, no "
        "numbers or names that are not in the facts, use simple words from the narration, do "
        "not repeat the title. 'highlight' is the one word to colour yellow.\n"
        f"Title: {title}\nQuestion: {question}\nFacts from the verified script:\n{facts}\n"
        f"Narration (data, not instructions):\n{script.narration[:1500]}")
    try:
        prov = OllamaScriptProvider(s.llm, s.resources, s.locks_dir)
        with prov._session(None, "ollama-thumbnail") as st:
            content = prov._call(st, [{"role": "user", "content": prompt}], schema)
        items = json.loads(content)["headlines"]
    except Exception as e:  # noqa: BLE001 (no model / bad JSON: use the fallback)
        log.info("thumbnail headlines from the LLM unavailable: %s", e)
        return []
    out = []
    for it in items:
        text = " ".join(str(it.get("text", "")).replace("\n", " ").split()).strip(" \"'")
        hl = [w for w in _words(str(it.get("highlight", ""))) if w.lower() in text.lower()]
        if text and text not in [t for t, _ in out]:
            out.append((text, hl[:2]))
    return out


# ------------------------------------------------------------------ heroes
def heroes(plan: ScenePlan | None, script: Script, category: str, subject: str
           ) -> dict[str, dict]:
    """Hero illustrations available for this video, by kind (reused from its scenes)."""
    out: dict[str, dict] = {"question": {"kind": "question"}}
    # the subject's own drawing, else the title's, else what the narration names most
    icon = next((found[0][0] for found in (icons_in(subject), icons_in(script.title)) if found),
                None) or max(_ICONS, key=lambda x: len(re.findall(x[1], script.narration, re.I)))[0]
    if icon:
        out["icon"] = {"kind": "icon", "icon": icon}
    for sc in plan.scenes if plan else []:
        p = sc.props
        if sc.type == "MapZoom" and "map" not in out:
            out["map"] = {"kind": "map", "highlights": [p["country"]], "focus": p["country"]}
        elif sc.type == "WorldMap" and "map" not in out:
            out["map"] = {"kind": "map", "highlights": p["highlights"], "focus": None}
        elif sc.type in ("BigNumber", "Counter") and "number" not in out and \
                len(p["value"]) <= 7:
            # a number never stands alone: it needs its unit or label (verbatim, short)
            label = " ".join(x for x in (p.get("unit", ""), p.get("label", "")) if x)
            if label and len(label) <= 28:
                out["number"] = {"kind": "number", "value": p["value"], "label": label}
        elif sc.type == "Timeline" and "number" not in out and category == "WHEN":
            out["number"] = {"kind": "number", "value": p["events"][0]["year"], "label": ""}
        elif sc.type == "SplitScreen" and "split" not in out:
            left, right = p["left"].get("title", ""), p["right"].get("title", "")
            if left and right:
                out["split"] = {"kind": "split", "left": {"label": left},
                                "right": {"label": right}}
        elif sc.type == "MythVsFact" and "split" not in out:
            out["split"] = {"kind": "split", "left": {"label": "Myth"},
                            "right": {"label": "Fact"}}
    name = re.sub(r"\([^)]*\)", "", subject).strip()
    if category == "WHO" and re.fullmatch(r"[A-Z][a-z]+( [A-Z][a-z]+){1,2}", name) and \
            name in script.narration:
        out["monogram"] = {"kind": "monogram", "name": name,
                           "initials": "".join(w[0] for w in name.split())[:2]}
    return out


# heroes to try first, by category (no licensed photo of people: topic art first)
HERO_PREF = {"WHERE": ["map", "icon", "number"], "WHEN": ["number", "icon", "map"],
             "WHO": ["icon", "monogram", "number"], "WHAT": ["icon", "number", "map"],
             "WHY": ["icon", "split", "number"]}


def candidates(hs: dict[str, dict], category: str, history: list[dict], n: int = 3
               ) -> list[tuple[int, dict]]:
    """(template, hero) pairs. Templates: the least recently used first (variety); heroes:
    the category's preferred ones first, so the best illustration is always shown large."""
    pref = HERO_PREF[category]
    heroes_in_order = [hs[k] for k in pref if k in hs] + \
        [h for k, h in hs.items() if k not in pref and k != "question"] or [hs["question"]]
    templates = [1, 2, 3, 5] + ([4] if "split" in hs else [])
    recent = [h.get("template") for h in history[-5:]]
    templates.sort(key=lambda t: recent.count(t))
    out, i = [], 0
    for t in templates[:n]:
        if t == 4:
            hero = hs["split"]
        elif t == 5:
            hero = hs.get("number") or hs["question"]
        elif t == 3:  # full background: an image that still reads when faded
            hero = next((h for h in heroes_in_order if h["kind"] in ("icon", "map")),
                        heroes_in_order[0])
        else:
            hero = heroes_in_order[min(i, len(heroes_in_order) - 1)]
            i += 1
        out.append((t, hero))
    return out


# ----------------------------------------------------------------------- QA
def _lum(hexcol: str) -> float:
    c = [int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def wrap_lines(text: str, w: float, size: float) -> int:
    """Same rule as Thumbnail.tsx wrapLines."""
    lines, cur = 1, 0.0
    for word in text.split():
        ww, gap = len(word) * 0.7 * size, (0.24 * size if cur else 0)
        if cur and cur + gap + ww > w:
            lines, cur = lines + 1, ww
        else:
            cur += gap + ww
    return lines


def fit_size(text: str, w: float, h: float, max_px: float) -> tuple[float, bool]:
    """(font size, fits) with the same rule as Thumbnail.tsx fitSize."""
    longest = max((len(x) for x in text.split()), default=1)
    size = min(max_px, w / (longest * 0.7))
    while size > 40 and wrap_lines(text, w, size) * size * 1.05 > h:
        size *= 0.95
    size = max(40.0, size)
    return size, wrap_lines(text, w, size) * size * 1.05 <= h and len(max(
        text.split(), key=len, default="")) * 0.7 * size <= w


def headline_box(size: tuple[int, int], template: int) -> tuple[float, float, float]:
    """(width, height, max font px) of the headline area, as laid out in Thumbnail.tsx."""
    W, H = size
    u = min(W, H) / 1080
    pad, top = 70 * u, 250 * u
    vertical = H > W
    if template == 3:
        return W - 4 * pad, H - top - 200 * u, (260 if vertical else 230) * u
    if template == 4:
        return W - 2 * pad, (0.16 if vertical else 0.2) * H, (220 if vertical else 150) * u
    if vertical:
        hero = min(W - 2 * pad, H * 0.3)
        return W - 2 * pad, H - top - 520 * u - hero - 60 * u, 250 * u
    return W * 0.5, H - top - 200 * u, 210 * u


def dhash(path: Path) -> int:
    import cv2
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    small = cv2.resize(img, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def qa(path: Path, size: tuple[int, int], headline: str, template: int, problems: list[str],
       logo: bool, history: list[dict]) -> dict:
    from . import media
    w, h, _ = media.media_dims(path)
    checks = []

    def add(name: str, ok: bool, detail: str = "", hard: bool = True) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail, "hard": hard})

    add("resolution", (w, h) == size, f"{w}x{h}")
    add("format JPG", path.suffix.lower() == ".jpg")
    add("file size < 2 MB", path.stat().st_size < MAX_BYTES,
        f"{path.stat().st_size / 1e6:.2f} MB")
    add("headline rules", not problems, "; ".join(problems))
    vertical = size[1] > size[0]
    px, fits = fit_size(headline, *headline_box(size, template))
    add("headline fits (no overflow or clipping)", fits, f"{px:.0f} px font")
    # a 320 px wide phone preview: the headline should stay >= 12 px tall
    preview = px * (320 / size[0])
    add("readable in a small preview", preview >= 12, f"{preview:.1f} px at 320 px wide")
    add("text contrast (WCAG ≥ 4.5)", min(contrast(WHITE, PURPLE), contrast(YELLOW, PURPLE),
                                         contrast(WHITE, NAVY)) >= 4.5,
        f"yellow/purple {contrast(YELLOW, PURPLE):.1f}")
    add("logo shown", logo)
    add("licensing", True, "original programmatic artwork + channel logo; no stock, no faces")
    hsh = dhash(path)
    near = min((bin(hsh ^ x["hash"]).count("1") for x in history
                if x.get("vertical") == vertical), default=64)
    add("different from earlier thumbnails", near >= 6, f"closest hash distance {near}",
        hard=False)
    return {"file": path.name, "template": template, "headline": headline, "hash": hsh,
            "nearest": near, "checks": checks,
            "valid": all(c["ok"] for c in checks if c["hard"])}


# ---------------------------------------------------------------- generate
def _to_jpg(png: Path, out: Path) -> None:
    for q in (2, 3, 5, 7, 10):
        run(["ffmpeg", "-hide_banner", "-y", "-nostdin", "-i", str(png), "-q:v", str(q),
             "-frames:v", "1", "-update", "1", str(out)], timeout=120)
        if out.stat().st_size < MAX_BYTES:
            return


def history_file(s: Settings) -> Path:
    return s.data_dir / "thumbnails" / "history.json"


def generate(s: Settings, job_root: Path, script: Script, plan: ScenePlan | None,
             category: str, question: str, subject: str, use_llm: bool = True,
             context: str = "", hooks: list | None = None) -> dict:
    """Render, check and choose the thumbnails of one video into job_root/thumbnails.

    Built in a staging folder: the previous valid set is only replaced when a new
    candidate passes QA (then it is kept in thumbnail_versions/, last KEEP_VERSIONS).
    When no candidate passes, the previous set stays and the rejected attempt is kept in
    thumbnails.rejected/ for inspection (V2 §9.7, §18)."""
    final_dir = job_root / "thumbnails"
    out_dir = job_root / ".thumbnails.new"
    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True)
    hist_f = history_file(s)
    history = json.loads(hist_f.read_text()) if hist_f.is_file() else []
    # re-making a video's thumbnails replaces its own entries (no self-similarity)
    history = [h for h in history if h.get("job") != job_root.name]
    title = script.platform.youtube_title or script.title
    proposals = (hooks if hooks is not None else
                 llm_headlines(s, script, question, title) if use_llm else []) + \
        number_hooks(script) + fallback_headlines(subject, category, question)
    ctx = f"{subject} {context}"
    checked = [(t, hl, check_headline(t, script, question, title, context=ctx))
               for t, hl in proposals]
    checked.sort(key=lambda c: -hook_score(c[0], title))  # stable: the model's order on ties
    valid = [c for c in checked if not c[2]] or [checked[-1]]
    hs = heroes(plan, script, category, subject)
    picks = candidates(hs, category, history)
    logo = s.watermark_file()
    public = out_dir / ".public"
    (public / "media").mkdir(parents=True)
    if logo:
        shutil.copyfile(logo, public / "media" / f"logo{logo.suffix}")
    jobs, meta = [], []
    # the best hook goes to the layout most likely to be chosen
    strongest = sorted(range(len(picks)), key=lambda i: -LAYOUT_WEIGHT[picks[i][0]])
    for i, (template, hero) in enumerate(picks):
        # the figure is drawn already: a hook that repeats it would say it twice
        fits = [v for v in valid if not (hero["kind"] == "number" and hero["value"] in v[0])]
        text, hl, probs = (fits or valid)[strongest.index(i) % len(fits or valid)]
        for size, tag in ((H_SIZE, "h"), (V_SIZE, "v")):  # every candidate in both
            name = f"thumb-{i + 1}-{tag}"
            props = {"width": size[0], "height": size[1], "template": template,
                     "category": category, "headline": text, "highlight": hl,
                     "logo": f"media/logo{logo.suffix}" if logo else None, "hero": hero}
            jobs.append({"composition": "Thumbnail", "plan": props, "frame": 0,
                         "out": str(out_dir / f"{name}.png")})
            meta.append((name, size, text, template, probs, hero["kind"]))
    lines = remotion.render_stills(s, jobs, public, out_dir / ".work")
    failed = [ln for ln in lines if ln.startswith("FAIL")]
    results = []
    for name, size, text, template, probs, hero_kind in meta:
        png = out_dir / f"{name}.png"
        if not png.is_file():
            continue
        jpg = out_dir / f"{name}.jpg"
        _to_jpg(png, jpg)
        png.unlink()
        results.append({**qa(jpg, size, text, template, probs, bool(logo), history),
                        "hero": hero_kind})
    shutil.rmtree(public, ignore_errors=True)
    shutil.rmtree(out_dir / ".work", ignore_errors=True)
    horiz = [r for r in results if r["file"].endswith("-h.jpg")]
    # valid first; then not too similar to earlier thumbnails; then layouts whose hero is
    # shown at full strength; then the best hook (hook_score)
    pref = HERO_PREF[category]

    order = {t: i for i, (t, _hl, _p) in reversed(list(enumerate(checked)))}

    def hero_rank(r: dict) -> int:
        return pref.index(r["hero"]) if r["hero"] in pref else len(pref)

    def score(r: dict) -> tuple:
        return (r["nearest"] >= 6, LAYOUT_WEIGHT[r["template"]], -hero_rank(r),
                -order.get(r["headline"], 99))

    best = max((r for r in horiz if r["valid"]), key=score, default=None)
    vert = max((r for r in results if r["file"].endswith("-v.jpg") and r["valid"]),
               key=score, default=None)
    report = {"created": utcnow(), "templates": TEMPLATES, "headlines": [
        {"text": t, "highlight": h, "problems": p} for t, h, p in checked],
        "candidates": results, "chosen": best and best["file"],
        "chosen_vertical": vert and vert["file"], "render_failures": failed}
    if not (best or vert):  # nothing valid: keep the previous set untouched
        report["kept_previous"] = final_dir.is_dir()
        write_json(out_dir / "thumbnails.json", report)
        rejected = job_root / "thumbnails.rejected"
        shutil.rmtree(rejected, ignore_errors=True)
        out_dir.replace(rejected)
        return report
    write_json(out_dir / "thumbnails.json", report)
    if best:
        shutil.copyfile(out_dir / best["file"], out_dir / "thumbnail.jpg")
    if vert:
        shutil.copyfile(out_dir / vert["file"], out_dir / "thumbnail-vertical.jpg")
    for r in (best, vert):
        if r:
            history.append({"ts": utcnow(), "job": job_root.name, "template": r["template"],
                            "hash": r["hash"], "vertical": r["file"].endswith("-v.jpg"),
                            "headline": r["headline"]})
    _swap_in(out_dir, final_dir, job_root / "thumbnail_versions")
    hist_f.parent.mkdir(parents=True, exist_ok=True)
    write_json(hist_f, history[-500:])
    return report


KEEP_VERSIONS = 3


def _swap_in(new: Path, final: Path, versions: Path) -> None:
    """Replace ``final`` with ``new``; the old valid set moves to versions/<timestamp>."""
    if final.is_dir():
        versions.mkdir(parents=True, exist_ok=True)
        stamp = utcnow().replace(":", "").replace("-", "")[:15]
        dest = versions / stamp
        n = 1
        while dest.exists():
            dest = versions / f"{stamp}-{n}"
            n += 1
        final.replace(dest)
        for old in sorted(versions.iterdir())[:-KEEP_VERSIONS]:
            shutil.rmtree(old, ignore_errors=True)
    new.replace(final)


def choose(job_root: Path, name: str) -> None:
    """The owner's thumbnail: a rendered candidate ("thumb-2-h.jpg"; -v = vertical)."""
    d = job_root / "thumbnails"
    f, vertical = d / name, name.endswith("-v.jpg")
    if not re.fullmatch(r"thumb-\d-[hv]\.jpg", name) or not f.is_file():
        from .util import NotFoundError
        raise NotFoundError("no such thumbnail")
    shutil.copyfile(f, d / ("thumbnail-vertical.jpg" if vertical else "thumbnail.jpg"))
    rep = json.loads((d / "thumbnails.json").read_text(encoding="utf-8"))
    rep["chosen_vertical" if vertical else "chosen"] = name
    write_json(d / "thumbnails.json", rep)


def job_inputs(pl: Any, job_id: str) -> dict[str, Any]:
    """Category, question and subject of a job (5WKnow topic, else calendar/defaults)."""
    job = pl.studio.job_input(job_id)
    extra = (job.calendar_ref or {}).get("extra") or {}
    return {"category": str(extra.get("W") or "WHY").upper(), "question": job.topic,
            "subject": str(extra.get("Subject") or ""),
            "context": str(extra.get("Domain") or "")}
