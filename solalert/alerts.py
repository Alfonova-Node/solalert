"""Pure alert-evaluation helpers (unit-testable, no I/O)."""
from dataclasses import dataclass


@dataclass
class AlertEvent:
    kind: str
    message: str


def crossed_above(old, new, threshold) -> bool:
    """True when the value crosses a threshold upward.

    The first observation (old is None) only establishes a baseline: alerting
    on it would fire immediately for every token already above the threshold.
    """
    if old is None or new is None or threshold is None:
        return False
    return old < threshold <= new


def pct_change(old, new) -> float:
    if old is None or new is None or old == 0:
        return 0.0
    return (new - old) / old * 100.0


def pct_triggered(old, new, threshold_pct) -> bool:
    if threshold_pct is None or old is None or new is None:
        return False
    return abs(pct_change(old, new)) >= threshold_pct


def fmt_usd(value) -> str:
    if value is None:
        return "n/a"
    value = float(value)
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.2f}K"
    if value >= 1:
        return f"${value:,.2f}"
    return f"${value:.8f}"


def fmt_price(value) -> str:
    if value is None:
        return "n/a"
    value = float(value)
    if value >= 1:
        return f"${value:,.4f}"
    return f"${value:.10f}".rstrip("0")
