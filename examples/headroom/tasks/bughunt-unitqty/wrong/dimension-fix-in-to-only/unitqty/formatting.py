"""Rounding and text output for quantities."""

from fractions import Fraction

from .parser import parse_unit

_MAX_DECIMALS = 9


def round_half_away(value, ndigits=0):
    """Round a Fraction to ``ndigits`` decimals, ties away from zero."""
    if not isinstance(ndigits, int) or ndigits < 0:
        raise ValueError("ndigits must be an integer >= 0")
    value = Fraction(value)
    scaled = value * 10 ** ndigits
    whole, rest = divmod(abs(scaled.numerator), scaled.denominator)
    if 2 * rest >= scaled.denominator:
        whole += 1
    if scaled < 0:
        whole = -whole
    return Fraction(whole, 10 ** ndigits)


def _terminating_digits(value):
    """Number of decimals needed to print ``value`` exactly, or None."""
    den = value.denominator
    twos = fives = 0
    while den % 2 == 0:
        den //= 2
        twos += 1
    while den % 5 == 0:
        den //= 5
        fives += 1
    if den != 1:
        return None
    return max(twos, fives)


def _fixed(value, digits):
    """Print an exactly-representable Fraction with ``digits`` decimals."""
    scaled = value * 10 ** digits
    assert scaled.denominator == 1
    n = scaled.numerator
    sign = "-" if n < 0 else ""
    text = str(abs(n)).rjust(digits + 1, "0")
    if digits:
        text = text[:-digits] + "." + text[-digits:]
    return sign + text


def decimal_text(value, digits=None):
    value = Fraction(value)
    if digits is None:
        exact = _terminating_digits(value)
        if exact is not None:
            text = _fixed(value, exact)
        else:
            text = _fixed(round_half_away(value, _MAX_DECIMALS), _MAX_DECIMALS)
            text = text.rstrip("0").rstrip(".")
    else:
        text = _fixed(round_half_away(value, digits), digits)
    if text.startswith("-") and set(text[1:]) <= {"0", "."}:
        text = text[1:]
    return text


def format_quantity(q, digits=None, unit=None):
    """Format a Quantity as ``"<number> <unit>"``."""
    if unit is not None:
        q = q.to(parse_unit(unit))
    text = decimal_text(q.value, digits)
    unit_text = str(q.unit)
    return f"{text} {unit_text}" if unit_text else text
