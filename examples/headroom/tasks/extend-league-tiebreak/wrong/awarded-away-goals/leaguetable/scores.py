"""Validation of goal counts and parsing of score strings."""

import re

_SCORE = re.compile(r"\s*([0-9]+)\s*[-:]\s*([0-9]+)\s*")


def check_goals(value, what="goals"):
    """Return ``value`` if it is a non-negative int (bools are rejected)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, got {type(value).__name__}")
    if value < 0:
        raise ValueError(f"{what} must not be negative, got {value}")
    return value


def parse_score(text):
    """Parse ``"2-1"``, ``"2 : 1"`` and the like into ``(home_goals, away_goals)``.

    Surrounding whitespace and whitespace around the separator are allowed; the separator
    is ``-`` or ``:``. Anything else raises ``ValueError``.
    """
    if not isinstance(text, str):
        raise TypeError("score must be a string")
    m = _SCORE.fullmatch(text)
    if m is None:
        raise ValueError(f"not a score: {text!r}")
    return int(m.group(1)), int(m.group(2))


def format_score(result):
    return f"{result.home_goals}-{result.away_goals}"
