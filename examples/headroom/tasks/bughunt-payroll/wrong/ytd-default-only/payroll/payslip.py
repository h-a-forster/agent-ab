"""Pay lines, deductions and the payslip."""

from dataclasses import dataclass
from decimal import Decimal

from .differentials import Differentials, differential_minutes
from .money import pro_rata, round_cents, to_decimal
from .overtime import OvertimeRules, period_totals
from .tax import period_tax

LINE_ORDER = ("regular", "overtime", "double", "night", "weekend")


@dataclass(frozen=True)
class PayLine:
    kind: str
    minutes: int
    cents_per_hour: Decimal
    amount: int


@dataclass(frozen=True)
class Deduction:
    """A pre-tax or post-tax deduction: a percent of gross pay or a fixed amount."""

    name: str
    pre_tax: bool
    percent: "Decimal | None" = None
    fixed_cents: "int | None" = None
    per_period_cap: "int | None" = None
    annual_cap: "int | None" = None

    def __post_init__(self):
        if (self.percent is None) == (self.fixed_cents is None):
            raise ValueError("give exactly one of percent and fixed_cents")
        if self.percent is not None:
            object.__setattr__(self, "percent", to_decimal(self.percent))
            if self.percent < 0:
                raise ValueError("percent must not be negative")
        if self.fixed_cents is not None and self.fixed_cents < 0:
            raise ValueError("fixed_cents must not be negative")
        for cap in (self.per_period_cap, self.annual_cap):
            if cap is not None and cap < 0:
                raise ValueError("caps must not be negative")


@dataclass(frozen=True)
class Payslip:
    lines: list
    gross: int
    pre_tax: dict
    taxable: int
    tax: int
    post_tax: dict
    net: int
    ytd: dict


def pay_lines(shifts, cents_per_hour, rules: OvertimeRules = OvertimeRules(),
              diffs: Differentials = Differentials(), overtime_multiplier="1.5",
              double_multiplier="2") -> list:
    """Earnings lines in the fixed order regular, overtime, double, night, weekend."""
    rate = to_decimal(cents_per_hour)
    totals = period_totals(shifts, rules)
    diff_minutes = differential_minutes(shifts, diffs)
    specs = [
        ("regular", totals["regular"], rate),
        ("overtime", totals["overtime"], rate * to_decimal(overtime_multiplier)),
        ("double", totals["double"], rate * to_decimal(double_multiplier)),
        ("night", diff_minutes["night"], Decimal(diffs.night_cents_per_hour)),
        ("weekend", diff_minutes["weekend"], Decimal(diffs.weekend_cents_per_hour)),
    ]
    lines = []
    for kind, minutes, line_rate in specs:
        if minutes:
            lines.append(PayLine(kind, minutes, line_rate, pro_rata(line_rate, minutes)))
    return lines


def deduction_amounts(gross_cents: int, deductions, available_cents=None, ytd={}):
    """Amounts for ``deductions`` applied in order, and the updated year-to-date totals.

    Returns ``(amounts, new_ytd)``; see README.md for the rules.
    """
    names = [d.name for d in deductions]
    if len(set(names)) != len(names):
        raise ValueError("duplicate deduction name")
    available = gross_cents if available_cents is None else available_cents
    amounts = {}
    totals = ytd
    for d in deductions:
        if d.percent is not None:
            amount = round_cents(Decimal(gross_cents) * d.percent / 100)
        else:
            amount = d.fixed_cents
        if d.per_period_cap is not None:
            amount = min(amount, d.per_period_cap)
        if d.annual_cap is not None:
            amount = min(amount, max(0, d.annual_cap - totals.get(d.name, 0)))
        amount = max(0, min(amount, available))
        available -= amount
        amounts[d.name] = amount
        totals[d.name] = totals.get(d.name, 0) + amount
    return amounts, totals


def compute_payslip(shifts, cents_per_hour, *, rules: OvertimeRules = OvertimeRules(),
                    diffs: Differentials = Differentials(), brackets=None,
                    periods_per_year: int = 52, deductions=(), ytd=None,
                    overtime_multiplier="1.5", double_multiplier="2") -> Payslip:
    """Gross to net for one pay period."""
    deductions = list(deductions)
    names = [d.name for d in deductions]
    if len(set(names)) != len(names):
        raise ValueError("duplicate deduction name")
    lines = pay_lines(shifts, cents_per_hour, rules, diffs, overtime_multiplier, double_multiplier)
    gross = sum(line.amount for line in lines)
    pre = [d for d in deductions if d.pre_tax]
    post = [d for d in deductions if not d.pre_tax]
    if ytd is None:
        ytd = {}
    pre_amounts, ytd_after_pre = deduction_amounts(gross, pre, gross, ytd)
    taxable = gross - sum(pre_amounts.values())
    tax = period_tax(taxable, brackets, periods_per_year) if brackets else 0
    post_amounts, new_ytd = deduction_amounts(gross, post, taxable - tax, ytd_after_pre)
    net = taxable - tax - sum(post_amounts.values())
    return Payslip(lines, gross, pre_amounts, taxable, tax, post_amounts, net, new_ytd)
