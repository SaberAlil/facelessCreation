"""Automated thumbnails (5WKnow master prompt §17).

For a job: a 2-5 word headline from the verified script (local LLM with strict checks, or a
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
from .research import _stem
from .scene_plan import _ICONS, ScenePlan
from .schemas import Script
from .util import run, utcnow, write_json

log = logging.getLogger("faceless")

H_SIZE, V_SIZE = (3840, 2160), (2160, 3840)
MAX_BYTES = 2 * 1024 * 1024
TEMPLATES = {1: "headline left, hero right", 2: "hero left, headline right",
             3: "full-background hero, headline overlay", 4: "comparison / split screen",
             5: "large central number or question"}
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
              "origins", "meaning", "you", "your", "we", "our", "us", "all", "about"}


# ------------------------------------------------------------------ headline
def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", text)


def check_headline(text: str, script: Script, question: str, title: str,
                   slogan: str = "Five Questions. Five Answers. Every Day.",
                   context: str = "") -> list[str]:
    """Problems with a headline ([] = valid): 2-5 words, ≤ 34 characters, no clickbait,
    every content word and number from the script/question, not just the title again,
    no slogan, no publication date."""
    probs = []
    words = _words(text)
    if not 2 <= len(words) <= 5:
        probs.append(f"{len(words)} words (2-5)")
    if len(text) > 34:
        probs.append(f"{len(text)} characters (max 34)")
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
        elif w not in HOOK_WORDS and _stem(re.sub(r"['’]s$", "", w)) not in src_stems:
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
    subj = re.sub(r"\([^)]*\)", "", subject).strip()
    words = _words(subj)[:4]
    if not words:
        words = [w for w in _words(question) if w.lower() not in HOOK_WORDS][:3]
    name = " ".join(words)
    tc = " ".join(w[:1].upper() + w[1:] for w in words)
    out: list[tuple[str, list[str]]] = []
    if category == "WHO" and len(words) >= 2 and all(w[0].isupper() for w in words):
        out.append((f"Meet {name}", words[-1:]))
    out += [(f"Inside the {tc}", words[-1:]), (f"The {tc} Explained", words[-1:]),
            (f"How {tc} Works", words[-1:]), (f"{name}?", words[-1:])]
    return [(x, hl) for x, hl in out if len(x) <= 34] or [(f"{name}?", words[-1:])]


def llm_headlines(s: Settings, script: Script, question: str, title: str
                  ) -> list[tuple[str, list[str]]]:
    """Three headline proposals from the local LLM (empty if unavailable)."""
    from .providers.llm import OllamaScriptProvider
    schema = {"type": "object", "properties": {"headlines": {
        "type": "array", "minItems": 3, "maxItems": 3, "items": {
            "type": "object", "properties": {"text": {"type": "string"},
                                             "highlight": {"type": "string"}},
            "required": ["text", "highlight"]}}}, "required": ["headlines"]}
    facts = "\n".join(f"- {c.text}" for c in script.claims[:12])
    prompt = (
        "Write three YouTube thumbnail headlines for an educational video. Each: 2 to 5 words, "
        "at most 34 characters, accurate, no clickbait, no exaggeration, no numbers or names "
        "that are not in the facts below. Complement the title, do not repeat it. "
        "'highlight' is the one word of the headline to colour yellow.\n"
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
        out.append((text, hl[:2]))
    return out


# ------------------------------------------------------------------ heroes
def heroes(plan: ScenePlan | None, script: Script, category: str, subject: str
           ) -> dict[str, dict]:
    """Hero illustrations available for this video, by kind (reused from its scenes)."""
    out: dict[str, dict] = {"question": {"kind": "question"}}
    text = f"{subject} {script.title} {script.narration}"
    icon = next((n for n, rx in _ICONS if re.search(rx, text, re.I)), None)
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
             context: str = "") -> dict:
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
    proposals = (llm_headlines(s, script, question, title) if use_llm else []) + \
        fallback_headlines(subject, category, question)
    ctx = f"{subject} {context}"
    checked = [(t, hl, check_headline(t, script, question, title, context=ctx))
               for t, hl in proposals]
    valid = [c for c in checked if not c[2]] or [checked[-1]]
    hs = heroes(plan, script, category, subject)
    picks = candidates(hs, category, history)
    logo = s.watermark_file()
    public = out_dir / ".public"
    (public / "media").mkdir(parents=True)
    if logo:
        shutil.copyfile(logo, public / "media" / f"logo{logo.suffix}")
    jobs, meta = [], []
    for i, (template, hero) in enumerate(picks):
        text, hl, probs = valid[i % len(valid)]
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
    # shown at full strength; then a 3-4 word headline
    weight = {1: 3, 2: 3, 4: 2, 5: 2, 3: 1}
    pref = HERO_PREF[category]

    def hero_rank(r: dict) -> int:
        return pref.index(r["hero"]) if r["hero"] in pref else len(pref)

    def score(r: dict) -> tuple:
        return (r["nearest"] >= 6, weight[r["template"]], -hero_rank(r),
                -abs(len(_words(r["headline"])) - 3.5))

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


def job_inputs(pl: Any, job_id: str) -> dict[str, Any]:
    """Category, question and subject of a job (5WKnow topic, else calendar/defaults)."""
    job = pl.studio.job_input(job_id)
    extra = (job.calendar_ref or {}).get("extra") or {}
    return {"category": str(extra.get("W") or "WHY").upper(), "question": job.topic,
            "subject": str(extra.get("Subject") or ""),
            "context": str(extra.get("Domain") or "")}
