"""Tier status from qualifying spend over a rolling window."""

from .dates import window_start
from .rules import TIERS


def qualifying_spend(spend, as_of):
    """Net qualifying cents dated within the 365-day window ending on ``as_of``.

    ``spend`` is an iterable of ``(date, cents)``; refunds are negative.
    """
    start = window_start(as_of)
    return sum(cents for d, cents in spend if start <= d <= as_of)


def tier_for_spend(cents):
    name = TIERS[0][0]
    for tier, threshold, _ in TIERS:
        if cents >= threshold:
            name = tier
    return name


def tier_on(spend, as_of):
    return tier_for_spend(qualifying_spend(spend, as_of))


def next_tier_gap(spend, as_of):
    """``(next tier name, cents still needed)`` or ``None`` at the top tier."""
    cents = qualifying_spend(spend, as_of)
    for tier, threshold, _ in TIERS:
        if cents < threshold:
            return tier, threshold - cents
    return None
