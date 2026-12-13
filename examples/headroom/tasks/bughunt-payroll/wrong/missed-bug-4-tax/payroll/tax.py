"""Progressive income tax on annual brackets."""

from dataclasses import dataclass
from decimal import Decimal

from .money import round_cents, to_decimal


@dataclass(frozen=True)
class Bracket:
    """Income up to and including ``upto`` annual cents is taxed at ``rate``.

    ``upto=None`` marks the top bracket. ``rate`` is a fraction such as ``"0.22"``.
    """

    upto: "int | None"
    rate: Decimal

    def __post_init__(self):
        object.__setattr__(self, "rate", to_decimal(self.rate))
        if not Decimal(0) <= self.rate <= Decimal(1):
            raise ValueError("rate must be between 0 and 1")
        if self.upto is not None and self.upto <= 0:
            raise ValueError("upto must be positive")


def _ordered(brackets) -> list:
    brackets = list(brackets)
    if not brackets:
        raise ValueError("no brackets")
    tops = [b for b in brackets if b.upto is None]
    if len(tops) != 1:
        raise ValueError("exactly one bracket must have upto=None")
    bounded = sorted((b for b in brackets if b.upto is not None), key=lambda b: b.upto)
    for a, b in zip(bounded, bounded[1:]):
        if a.upto == b.upto:
            raise ValueError("duplicate bracket bound")
    return bounded + tops


def _exact_tax(income: int, brackets) -> Decimal:
    if income < 0:
        raise ValueError("income must not be negative")
    total = Decimal(0)
    lower = 0
    for b in _ordered(brackets):
        upper = income if b.upto is None else min(income, b.upto)
        if upper > lower:
            total += (upper - lower) * b.rate
        if b.upto is None or income <= b.upto:
            break
        lower = b.upto
    return total


def annual_tax(income_cents: int, brackets) -> int:
    """Tax on an annual income, rounded half up to a whole cent."""
    return round_cents(_exact_tax(income_cents, brackets))


def period_tax(taxable_cents: int, brackets, periods_per_year: int) -> int:
    """Tax for one pay period by annualisation (see README.md)."""
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")
    annual = annual_tax(taxable_cents * periods_per_year, brackets)
    return round_cents(Decimal(annual) / periods_per_year)


def marginal_rate(income_cents: int, brackets) -> Decimal:
    """Rate of the bracket that the last cent of ``income_cents`` falls in."""
    if income_cents < 0:
        raise ValueError("income must not be negative")
    for b in _ordered(brackets):
        if b.upto is None or income_cents <= b.upto:
            return b.rate
    raise AssertionError("unreachable")
