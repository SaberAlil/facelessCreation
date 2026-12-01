"""Source URLs and description limits in the export texts (master prompt V2 §9.5)."""

from __future__ import annotations

from faceless_studio.export import (
    _youtube_clean,
    fit_description,
    source_lines,
    source_url,
)
from faceless_studio.schemas import Source


def test_source_url_encoding():
    assert source_url("https://en.wikipedia.org/wiki/Gruen_(TV_program)") == \
        "https://en.wikipedia.org/wiki/Gruen_%28TV_program%29"
    # valid escapes, query and fragment are kept; no double encoding
    assert source_url("https://example.org/a%28b%29?q=x%20y&n=1#part") == \
        "https://example.org/a%28b%29?q=x%20y&n=1#part"
    assert source_url("https://example.org/100%") == "https://example.org/100%25"
    assert source_url("https://example.org/caf%C3%A9") == "https://example.org/caf%C3%A9"
    assert source_url("https://example.org/café") == "https://example.org/caf%C3%A9"
    # Markdown removed
    assert source_url("[Gruen](https://en.wikipedia.org/wiki/Gruen_(TV_program))") == \
        "https://en.wikipedia.org/wiki/Gruen_%28TV_program%29"
    assert source_url("<https://example.org/x>") == "https://example.org/x"
    assert source_url(r"https://en.wikipedia.org/wiki/Gruen_\(TV_program\)") == \
        "https://en.wikipedia.org/wiki/Gruen_%28TV_program%29"


def test_unsafe_urls_refused():
    for bad in ("javascript:alert(1)", "data:text/html,x", "file:///etc/passwd",
                "https://user:pw@example.org/", "https://exa mple.org/", "ftp://x.org/a",
                "https://example.org/\nInjected", ""):
        assert source_url(bad) == "", bad


def test_source_lines_never_cut_inside_an_entry():
    srcs = [Source(id=f"S{i}", url=f"https://example.org/{'x' * 80}/{i}",
                   title=f"Source *{i}* title") for i in range(60)]
    text, left = source_lines(srcs, max_bytes=1000)
    assert len(text.encode()) <= 1000 and left > 0
    entries = text.split("\n\n")
    for e in entries:
        title, url = e.split("\n")
        assert url.startswith("https://example.org/") and url.endswith(title.split()[1])
        assert "*" not in title


def test_description_limit_and_markdown():
    blocks = ["intro " * 10, "x" * 4990, "Sources:\nA\nhttps://a.org/"]
    out = fit_description(blocks)
    assert len(out.encode()) <= 5000 and "x" * 4990 not in out and "https://a.org/" in out
    assert _youtube_clean("See [Gruen](https://en.wikipedia.org/wiki/Gruen_(TV_program)) <b>") \
        == "See Gruen: https://en.wikipedia.org/wiki/Gruen_%28TV_program%29 ‹b›"


def test_title_candidates_follow_the_rules():
    from faceless_studio.titles import candidates, problems
    r = candidates("Why is the sky blue?", "Blue sky", "Why Is The Sky Blue?", "Sky (optics)")
    assert len(r["candidates"]) >= 5 and r["selected"] == "Why Is The Sky Blue?"
    assert all("(" not in c["title"] for c in r["candidates"][3:6])  # bracket dropped
    assert problems("SHOCKING TRUTH about the sky!!") and problems("x" * 101)
    r = candidates("Why is the sky blue?", "Blue sky", "INSANE SKY SECRET", "")
    assert r["selected"] == "Why is the sky blue?"  # invalid and too-short ones skipped
