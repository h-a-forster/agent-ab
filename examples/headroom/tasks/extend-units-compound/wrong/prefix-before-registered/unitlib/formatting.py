"""Turning quantities into text and back."""

from __future__ import annotations

import math

from .errors import UnitError
from .quantity import Quantity
from .unit import DIMENSIONLESS_UNIT


def format_quantity(q: Quantity, digits=None, unit=None) -> str:
    """``q`` as ``"<value> <unit>"`` (just the value for the unit ``1``).

    With ``unit`` the quantity is converted first. With ``digits`` the value is written with
    exactly that many digits after the decimal point; otherwise as ``str(float)`` does.
    """
    if unit is not None:
        q = q.to(unit)
    if digits is None:
        value = str(q.value)
    else:
        if isinstance(digits, bool) or not isinstance(digits, int) or digits < 0:
            raise ValueError("digits must be a non-negative integer")
        value = f"{q.value:.{digits}f}"
    if q.unit == DIMENSIONLESS_UNIT:
        return value
    return f"{value} {q.unit}"


def parse_quantity(text: str) -> Quantity:
    """Parse ``"<number> <unit>"`` (e.g. ``"9.81 m/s^2"``) or a bare number.

    Surrounding whitespace is ignored; the number and the unit are separated by whitespace.
    The number is anything ``float()`` accepts except NaN and infinities. Raises
    ``UnitError`` on malformed text and ``UnknownUnitError`` on an unknown unit.
    """
    if not isinstance(text, str):
        raise TypeError("parse_quantity expects a string")
    parts = text.split(None, 1)
    if not parts:
        raise UnitError(f"expected '<number> <unit>', got {text!r}")
    number = parts[0]
    try:
        value = float(number)
    except ValueError:
        raise UnitError(f"not a number: {number!r}") from None
    if not math.isfinite(value):
        raise UnitError(f"not a finite number: {number!r}")
    if len(parts) == 1:
        return Quantity(value, DIMENSIONLESS_UNIT)
    return Quantity(value, parts[1].strip())
