"""Turning quantities into text and back."""

from __future__ import annotations

import math

from .errors import UnitError
from .quantity import Quantity


def format_quantity(q: Quantity, digits=None, unit=None) -> str:
    """``q`` as ``"<value> <unit>"``.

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
    return f"{value} {q.unit}"


def parse_quantity(text: str) -> Quantity:
    """Parse ``"<number> <unit>"``, e.g. ``"3.5 km"``.

    Surrounding whitespace is ignored; the number and the unit are separated by whitespace.
    The number is anything ``float()`` accepts except NaN and infinities. Raises
    ``UnitError`` on malformed text and ``UnknownUnitError`` on an unknown unit.
    """
    if not isinstance(text, str):
        raise TypeError("parse_quantity expects a string")
    parts = text.split(None, 1)
    if len(parts) != 2:
        raise UnitError(f"expected '<number> <unit>', got {text!r}")
    number, unit = parts
    try:
        value = float(number)
    except ValueError:
        raise UnitError(f"not a number: {number!r}") from None
    if not math.isfinite(value):
        raise UnitError(f"not a finite number: {number!r}")
    return Quantity(value, unit.strip())
