"""Decimal helpers shared by the whole package."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .errors import InvalidValue

CENT = Decimal("0.01")
ZERO = Decimal(0)
HUNDRED = Decimal(100)


def to_decimal(value, what="value"):
    """Convert an int, str or Decimal to a finite Decimal.

    Floats and bools are rejected so that binary rounding errors never reach a grade.
    """
    if isinstance(value, (bool, float)):
        raise InvalidValue(f"{what} must be an int, str or Decimal, not {type(value).__name__}")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        try:
            result = Decimal(value.strip())
        except InvalidOperation:
            raise InvalidValue(f"{what} is not a number: {value!r}") from None
    else:
        raise InvalidValue(f"{what} must be an int, str or Decimal, not {type(value).__name__}")
    if not result.is_finite():
        raise InvalidValue(f"{what} must be finite: {value!r}")
    return result


def round2(value):
    """Round a Decimal to two decimal places."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def fmt2(value):
    """Format a Decimal with exactly two decimals, e.g. ``Decimal('7') -> '7.00'``."""
    return format(round2(value), "f")


def mean(values):
    """Arithmetic mean of a non-empty list of Decimals (not rounded)."""
    return sum(values, ZERO) / len(values)


def median(values):
    """Median of a non-empty list of Decimals (not rounded)."""
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2
