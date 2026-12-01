"""Build the 5W calendar: your 365-day calendar ("why" explainers) plus, for December,
Who / What / Where / When topics from a plan file (formats: why explainer, ranked, facts),
with real sources. Each December day gets one video per W.

    python backend/scripts/build_three_per_day_calendar.py
    faceless calendar import content/faceless_calendar_5w.xlsx --replace

The original workbook is not changed. For every extra topic:
  1. the planned Wikipedia articles are verified to exist (not disambiguation pages) and
     their canonical URLs are used;
  2. Crossref (free DOI registry): the most-cited journal article whose title contains the
     planned phrase's words, linked by DOI; skipped when nothing matches.
Every link comes from a live API answer; nothing is invented. These are starting points
for research: check them before you rely on them. A report CSV lists every match.
Lookups are cached (data/cache/calendar_extra_sources.json), so re-running is cheap.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fill_calendar_sources import crossref_paper, verify_wiki_titles  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", type=Path,
                    default=REPO / "content/faceless_content_365_day_calendar.xlsx")
    ap.add_argument("--extra", type=Path, default=REPO / "content/december_2026_extra_topics.tsv")
    ap.add_argument("--out", type=Path, default=REPO / "content/faceless_calendar_5w.xlsx")
    ap.add_argument("--report", type=Path,
                    default=REPO / "content/december_2026_extra_sources_report.csv")
    args = ap.parse_args()

    wb = openpyxl.load_workbook(args.base, read_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()
    head = [str(h) if h is not None else "" for h in rows[0]]
    i_date, i_pillar = head.index("Date (editable)"), head.index("Content pillar")
    i_topic, i_status = head.index("Video topic / working hook"), head.index("Status")
    i_src = head.index("Research / sources")
    entries = []
    for r in rows[1:]:
        if not r or r[i_topic] in (None, ""):
            continue
        entries.append({"date": str(r[i_date])[:10], "series": "why", "w": "why", "idx": 0,
                        "row": r})

    extra = list(csv.DictReader(args.extra.open(encoding="utf-8"), delimiter="\t"))
    cache_file = REPO / "data/cache/calendar_extra_sources.json"
    cache = json.loads(cache_file.read_text()) if cache_file.is_file() else {}
    titles = [t.strip() for e in extra for t in e["wikipedia_title"].split(";") if t.strip()]
    missing = [t for t in titles if f"wiki:{t}" not in cache]
    if missing:
        for t, info in verify_wiki_titles(missing).items():
            cache[f"wiki:{t}"] = info
    report = []
    for idx, e in enumerate(extra, 1):
        links, notes = [], []
        for t in (x.strip() for x in e["wikipedia_title"].split(";") if x.strip()):
            info = cache.get(f"wiki:{t}")
            if info:
                links.append(info["url"])
            else:
                notes.append(f"no Wikipedia article '{t}'")
        # empty paper_query = no paper (a checked-and-rejected match is worse than none)
        key = f"paper:{e['paper_query']}"
        if not e["paper_query"].strip():
            key = ""
        elif key not in cache:
            try:
                cache[key] = crossref_paper(e["paper_query"])
            except Exception as ex:  # noqa: BLE001 (network: leave it out, report it)
                notes.append(f"paper lookup failed: {ex}")
        links = list(dict.fromkeys(links))  # two titles can redirect to one article
        paper = cache.get(key) if key else None
        if paper:
            links.append(paper["url"])
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(cache, indent=1))
        r = [None] * len(head)
        r[i_date], r[i_pillar], r[i_topic] = e["date"], e["pillar"], e["topic"]
        r[i_status], r[i_src] = "Idea", "\n".join(links) or None
        # within a day: the plan file's order (days already made keep their numbers)
        entries.append({"date": e["date"], "series": e["series"], "w": e.get("w", ""),
                        "idx": idx, "row": r})
        report.append({"date": e["date"], "series": e["series"], "w": e.get("w", ""),
                       "topic": e["topic"],
                       "wikipedia": " ".join(x for x in links if "wikipedia" in x),
                       "paper": f"{paper['title']} ({paper['url']})" if paper else "",
                       "notes": "; ".join(notes)})

    entries.sort(key=lambda x: (x["date"], x["idx"]))
    out = openpyxl.Workbook()
    sh = out.active
    sh.title = "5W calendar"
    sh.append(["Day", "Date (editable)", "Series", "W", *head[2:]])
    for n, en in enumerate(entries, 1):
        r = en["row"]
        sh.append([n, en["date"], en["series"], en["w"], *list(r[2:])])
    out.save(args.out)
    with args.report.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(report[0]))
        w.writeheader()
        w.writerows(report)
    no_src = [x for x in report if not x["wikipedia"]]
    print(f"{args.out.name}: {len(entries)} videos ({len(extra)} new); "
          f"{sum(1 for x in report if x['paper'])} with a paper; "
          f"{len(no_src)} new topics without a Wikipedia source")
    for x in report:
        if x["notes"]:
            print(f"  {x['date']} {x['series']}: {x['notes']}")


if __name__ == "__main__":
    main()
