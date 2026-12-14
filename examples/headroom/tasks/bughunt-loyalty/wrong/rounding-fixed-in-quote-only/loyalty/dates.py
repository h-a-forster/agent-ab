"""Calendar helpers. Every date is a ``datetime.date`` passed in by the caller."""

from datetime import date, timedelta

WINDOW_DAYS = 365


def end_of_month(year, month):
    if month == 12:
        return date(year, 12, 31)
    return date(year, month + 1, 1) - timedelta(days=1)


def add_months(year, month, n):
    """``(year, month)`` moved ``n`` months forward."""
    index = year * 12 + (month - 1) + n
    return index // 12, index % 12 + 1


def expiry_for(earned):
    """Last day of the 12th month after the month ``earned`` falls in."""
    year, month = add_months(earned.year, earned.month, 12)
    return end_of_month(year, month)


def window_start(as_of):
    """First day of the rolling window: the 365 days ending on ``as_of`` (inclusive)."""
    return as_of - timedelta(days=WINDOW_DAYS - 1)


def day_before(d):
    return d - timedelta(days=1)
