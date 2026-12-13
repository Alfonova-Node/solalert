from solalert.alerts import (
    crossed_above,
    fmt_price,
    fmt_usd,
    pct_change,
    pct_triggered,
)


def test_crossed_above_needs_baseline():
    assert not crossed_above(None, 10, 5)      # first observation = baseline
    assert crossed_above(4, 6, 5)
    assert not crossed_above(6, 7, 5)          # already above
    assert not crossed_above(6, 4, 5)          # moving down
    assert not crossed_above(4, 6, None)


def test_pct_helpers():
    assert pct_change(100, 110) == 10.0
    assert pct_change(None, 110) == 0.0
    assert pct_change(0, 110) == 0.0
    assert pct_triggered(100, 106, 5)
    assert not pct_triggered(100, 104, 5)
    assert pct_triggered(100, 94, 5)           # absolute move


def test_formatting():
    assert fmt_usd(1_500_000) == "$1.50M"
    assert fmt_usd(None) == "n/a"
    assert fmt_price(0.00001234).startswith("$0.0000123")
    assert fmt_price(2.5) == "$2.5000"
