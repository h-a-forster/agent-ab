"""Late-submission rules."""

from datetime import datetime, timedelta

from .errors import InvalidValue
from .numbers import HUNDRED, ZERO

DAY = timedelta(days=1)


def late_days(submitted, due):
    """Number of started 24-hour periods between ``due`` and ``submitted``.

    Returns 0 when either time is None or the work was handed in at or before ``due``.
    """
    for value, what in ((submitted, "submitted"), (due, "due")):
        if value is not None and not isinstance(value, datetime):
            raise InvalidValue(f"{what} must be a datetime or None")
    if submitted is None or due is None or submitted <= due:
        return 0
    delta = submitted - due
    whole, rest = divmod(delta, DAY)
    return whole + (1 if rest else 0)


def penalised_points(points, possible, days, penalty_percent, max_late_days):
    """Points left after the late penalty for ``days`` late days."""
    if days == 0:
        return points
    if days > max_late_days:
        return ZERO
    deduction = possible * penalty_percent * days / HUNDRED
    return max(ZERO, points - deduction)
