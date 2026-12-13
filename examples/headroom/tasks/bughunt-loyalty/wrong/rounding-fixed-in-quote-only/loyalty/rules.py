"""Earning rules: categories, tiers and rounding."""

from fractions import Fraction

from .errors import LoyaltyError

# points per whole currency unit (100 cents)
CATEGORY_RATES = {
    "grocery": 1,
    "fuel": 2,
    "dining": 3,
    "electronics": 1,
    "giftcard": 0,
}

# categories whose spend does not count towards tier qualification
NON_QUALIFYING = frozenset({"giftcard"})

# (name, qualifying spend threshold in cents, multiplier), lowest first
TIERS = (
    ("bronze", 0, Fraction(1)),
    ("silver", 50_000, Fraction(5, 4)),
    ("gold", 150_000, Fraction(3, 2)),
)


def multiplier(tier):
    for name, _, mult in TIERS:
        if name == tier:
            return mult
    raise LoyaltyError(f"unknown tier {tier!r}")


def round_half_away(value):
    """Round a ``Fraction`` to the nearest integer, halves away from zero."""
    return round(Fraction(value))


def check_lines(lines):
    """Validate ``[(category, cents), ...]``: known categories, positive int amounts."""
    lines = list(lines)
    if not lines:
        raise LoyaltyError("no lines")
    for category, cents in lines:
        if category not in CATEGORY_RATES:
            raise LoyaltyError(f"unknown category {category!r}")
        if not isinstance(cents, int) or isinstance(cents, bool) or cents <= 0:
            raise LoyaltyError("line amounts must be positive integers (cents)")
    return lines


def line_points(category, cents, mult):
    """Points for one line: cents * rate * multiplier / 100, rounded half away from zero."""
    return round_half_away(Fraction(cents) * CATEGORY_RATES[category] * mult / 100)


def quote(lines, tier):
    """Points a purchase of ``lines`` earns at ``tier`` (sum of the rounded line points)."""
    lines = check_lines(lines)
    mult = multiplier(tier)
    total = 0
    for category, cents in lines:
        exact = Fraction(cents) * CATEGORY_RATES[category] * mult / 100
        total += int(exact + Fraction(1, 2))
    return total


def qualifying_cents(lines):
    return sum(cents for category, cents in lines if category not in NON_QUALIFYING)
