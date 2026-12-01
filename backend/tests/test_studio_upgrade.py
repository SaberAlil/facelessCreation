from faceless_studio.evidence import _numbers
from faceless_studio.export import source_url


def test_numeric_precision():
    assert _numbers("3.14") != _numbers("314")
    assert _numbers("-10") != _numbers("10")
    assert _numbers("10%") != _numbers("10")
    assert _numbers("1,000") == _numbers("1000")


def test_source_url():
    assert source_url("https://en.wikipedia.org/wiki/Gruen_(TV_program)") == (
        "https://en.wikipedia.org/wiki/Gruen_%28TV_program%29")
    assert source_url("https://example.org/a%28b%29?q=x%20y#part") == (
        "https://example.org/a%28b%29?q=x%20y#part")
    assert not source_url("javascript:alert(1)")
