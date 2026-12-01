from __future__ import annotations

from datetime import date

import pytest
from conftest import SAMPLES

from faceless_studio.calendar import (
    calendar_entry,
    calendar_range,
    parse_calendar,
    store_calendar,
)
from faceless_studio.util import FacelessError, ValidationFailed


def test_sample_csv(studio):
    imp = parse_calendar(SAMPLES / "calendar.csv")
    assert imp.mapping == {"topic": "Topic", "date": "Date", "day": "Day"}
    assert len(imp.rows) == 7
    assert imp.rows[0].extra == {"Pillar": "Everyday economics"}
    store_calendar(studio.db, imp)
    assert calendar_entry(studio.db, day=3)["topic"].startswith("Why airline")
    assert calendar_entry(studio.db, on_date="2027-01-02")["day"] == 2
    assert len(calendar_range(studio.db, start="2027-01-02", end="2027-01-04")) == 3
    with pytest.raises(FacelessError, match="already imported"):
        store_calendar(studio.db, imp)
    store_calendar(studio.db, imp, replace=True)


def _xlsx(path, rows, title="Plan 2027", preamble=()):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title
    for r in preamble:
        ws.append(r)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def test_xlsx_with_title_rows_and_real_dates(tmp_path):
    p = _xlsx(tmp_path / "cal.xlsx", [
        ["Day #", "Publish Date", "Video Topic", "Hook"],
        [1, date(2027, 1, 1), "  Why   prices end in 99 ", "x"],
        [2, date(2027, 1, 2), "Why coffee has sizes", None],
        [None, None, None, None],
    ], preamble=[["The Hidden Logic — 365 day calendar"], []])
    imp = parse_calendar(p)
    assert imp.sheet == "Plan 2027"
    assert [r.topic for r in imp.rows] == ["Why prices end in 99", "Why coffee has sizes"]
    assert imp.rows[0].original_topic == "  Why   prices end in 99 "
    assert imp.rows[0].date == "2027-01-01"
    assert imp.rows[0].source_row == 4


@pytest.mark.parametrize("rows,msg", [
    ([["Day", "Topic"], [1, "A topic"], [1, "Other"]], "duplicate day"),
    ([["Day", "Date", "Topic"], *[[i, "2027-01-01", f"T{i}"] for i in range(1, 7)]],
     "more than 5 videos"),
    ([["Day", "Topic", "Series"], [1, "A", "vlog"]], "unknown series"),
    ([["Day", "Topic", "W"], [1, "A", "how"]], "unknown W"),
    ([["Day", "Topic"], [1, "Same"], [2, "same"]], "duplicate topic"),
    ([["Day", "Topic"], [1, ""]], "empty topic"),
    ([["Day", "Date", "Topic"], [1, "next tuesday", "A"]], "unrecognised date"),
])
def test_rejects_bad_rows(tmp_path, rows, msg):
    p = _xlsx(tmp_path / "bad.xlsx", rows)
    with pytest.raises(ValidationFailed, match=msg):
        parse_calendar(p)


def test_five_w_per_day(tmp_path):
    from faceless_studio.calendar import series_of, w_of
    ws = ["why", "what", "when", "who", "where"]
    p = _xlsx(tmp_path / "5w.xlsx", [["Day", "Date", "Series", "W", "Topic"],
                                     *[[i + 1, "2027-01-01", "facts" if w == "when" else "why",
                                        w.upper(), f"Topic {w}"] for i, w in enumerate(ws)]])
    rows = [{"extra": r.extra} for r in parse_calendar(p).rows]
    assert [w_of(r) for r in rows] == ws
    assert series_of(rows[2]) == "facts" and w_of({"extra": {}}) == ""


def test_missing_topic_column(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("a,b\n1,2\n")
    with pytest.raises(ValidationFailed, match="no topic column"):
        parse_calendar(p)


def test_explicit_columns(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("When,Idea\n2027-02-01,Alpha\n2027-02-02,Beta\n")
    imp = parse_calendar(p, topic_col="Idea", date_col="When")
    assert [(r.day, r.date) for r in imp.rows] == [(1, "2027-02-01"), (2, "2027-02-02")]


def test_batch_creates_once_and_stops_at_gates(pipeline):
    from rich.console import Console

    from faceless_studio.batch import run_batch
    store_calendar(pipeline.studio.db, parse_calendar(SAMPLES / "calendar.csv"))
    con = Console(file=open("/dev/null", "w"))  # noqa: SIM115
    res = run_batch(pipeline, con, None, None, "1-7", 3, False, True, False, None)
    assert [r["day"] for r in res] == [1, 2, 3]
    assert all(r["gate"].state.value == "DRAFT" and not r["error"] for r in res)
    again = run_batch(pipeline, con, None, None, "1-7", 7, False, True, False, None)
    assert len(pipeline.studio.list_jobs()) == 7  # no duplicate jobs for days 1-3
    assert {r["job"] for r in again[:3]} == {r["job"] for r in res}
    assert run_batch(pipeline, con, None, None, "1-7", 7, True, True, False, None) == []


def test_three_videos_per_date_with_series(tmp_path, studio):
    from faceless_studio.calendar import calendar_range, series_of, store_calendar
    p = _xlsx(tmp_path / "three.xlsx", [
        ["Day", "Date", "Series", "Topic"],
        [1, "2027-01-01", "why", "Why prices end in 99"],
        [2, "2027-01-01", "ranked", "Ranking 5 pricing tricks"],
        [3, "2027-01-01", "facts", "5 facts about receipts"],
        [4, "2027-01-02", "", "Why coffee has sizes"]])
    imp = parse_calendar(p)
    store_calendar(studio.db, imp)
    rows = calendar_range(studio.db, start="2027-01-01", end="2027-01-01")
    assert [series_of(r) for r in rows] == ["why", "ranked", "facts"]
    assert series_of(calendar_range(studio.db, day_from=4, day_to=4)[0]) == "why"  # default


def test_old_database_migrated_keeps_rows(tmp_path):
    import sqlite3

    from faceless_studio.db import Database
    db_file = tmp_path / "old.sqlite3"
    c = sqlite3.connect(db_file)
    c.executescript("""
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO meta VALUES ('schema_version', '1');
        CREATE TABLE calendar (day INTEGER PRIMARY KEY, date TEXT UNIQUE, topic TEXT NOT NULL,
          original_topic TEXT NOT NULL, source_file TEXT NOT NULL, source_sheet TEXT,
          source_row INTEGER NOT NULL, extra TEXT);
        INSERT INTO calendar VALUES (1, '2027-01-01', 'A', 'A', 'f.xlsx', NULL, 2, '{}');""")
    c.commit()
    c.close()
    db = Database(db_file)
    assert db.one("SELECT topic FROM calendar WHERE day = 1")["topic"] == "A"
    db.execute("INSERT INTO calendar VALUES (2, '2027-01-01', 'B', 'B', 'f.xlsx', NULL, 3, '{}')")
    assert len(db.all("SELECT * FROM calendar WHERE date = '2027-01-01'")) == 2
    assert db.one("SELECT value FROM meta WHERE key = 'schema_version'")["value"] == "3"
