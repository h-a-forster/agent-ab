"""Number parsing, unit conversion and rounding helpers."""

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation

from .errors import InvalidInput

LB_PER_KG = Decimal("2.20462")
CM_PER_IN = Decimal("2.54")
ONE = Decimal(1)


def to_decimal(value, what="value"):
    """Parse an int, float, str or Decimal into a finite Decimal (floats via ``str``)."""
    if isinstance(value, bool):
        raise InvalidInput(f"{what} must be a number")
    if isinstance(value, float):
        value = str(value)
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        try:
            value = Decimal(value.strip())
        except InvalidOperation:
            raise InvalidInput(f"{what} is not a number: {value!r}") from None
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvalidInput(f"{what} must be a finite number")
    return value


def ceil_whole(value):
    """Smallest integer >= value, as an int."""
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def whole_inches(value):
    """A length in inches rounded up to a whole inch, as an int."""
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def round_cents(value):
    """Round a Decimal amount of cents to a whole cent, half away from zero."""
    return int(value.to_integral_value(rounding=ROUND_HALF_UP))


def kg_to_lb(value):
    return value * LB_PER_KG


def cm_to_in(value):
    return value / CM_PER_IN
