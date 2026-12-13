"""Whole-cent money helpers.

All amounts in the library are ``int`` cents. Intermediate results are exact ``Decimal`` values
and are rounded to whole cents only where the README says so, always half up.
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_ONE = Decimal(1)


def to_decimal(value) -> Decimal:
    """Convert an int, str or Decimal to Decimal exactly. Floats are refused."""
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError("use int, str or Decimal, not %s" % type(value).__name__)
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        try:
            return Decimal(value.strip())
        except InvalidOperation:
            raise ValueError("not a number: %r" % value) from None
    raise TypeError("use int, str or Decimal, not %s" % type(value).__name__)


def round_cents(value) -> int:
    """Round an exact amount of cents to a whole cent, half up (away from zero)."""
    return int(to_decimal(value).quantize(_ONE, rounding=ROUND_HALF_UP))


def pro_rata(cents_per_hour, minutes: int, multiplier="1") -> int:
    """Pay for ``minutes`` at ``cents_per_hour`` times ``multiplier``, rounded once."""
    exact = to_decimal(cents_per_hour) * minutes * to_decimal(multiplier) / 60
    return round_cents(exact)


def parse_money(text: str) -> int:
    """Parse ``"$1,234.56"``, ``"12"``, ``"12.5"`` or ``"-3.10"`` into cents.

    At most two decimal places; anything else is a ``ValueError``.
    """
    s = text.strip()
    negative = s.startswith("-")
    if negative:
        s = s[1:]
    if s.startswith("$"):
        s = s[1:]
    s = s.replace(",", "")
    if not s or s.count(".") > 1:
        raise ValueError("bad amount: %r" % text)
    whole, _, frac = s.partition(".")
    if not whole:
        whole = "0"
    if not whole.isdigit() or (frac and not frac.isdigit()) or len(frac) > 2:
        raise ValueError("bad amount: %r" % text)
    cents = int(whole) * 100 + int((frac + "00")[:2])
    return -cents if negative else cents


def format_cents(cents: int) -> str:
    """Format cents as ``"$1,234.56"`` (``"-$0.05"`` for negatives)."""
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(cents), 100)
    return "%s$%s.%02d" % (sign, format(whole, ","), frac)
