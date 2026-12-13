# payroll

Hourly payroll: timesheets, daily and weekly overtime, night and weekend differentials,
progressive income tax and capped deductions. Standard library only.

```python
from payroll import Bracket, Deduction, Differentials, compute_payslip, parse_timesheet

shifts = parse_timesheet("""
2026-11-16 09:00-17:30 break 12:00-12:30
2026-11-17 22:00-06:00
""")
slip = compute_payslip(
    shifts, 2500,                                  # $25.00 an hour
    diffs=Differentials(night_cents_per_hour=150),
    brackets=[Bracket(1_000_000, "0.10"), Bracket(None, "0.20")],
    periods_per_year=52,
    deductions=[Deduction("retirement", pre_tax=True, percent="5", annual_cap=2_300_000)],
)
slip.net
```

This file is the specification of the library's behaviour.

## Money (`payroll.money`)

* Every amount is an `int` number of cents. Rates (`cents_per_hour`, multipliers, tax rates,
  percents) may be `int`, `str` or `Decimal`; floats are refused with `TypeError`.
* Intermediate results are exact `Decimal`s. They are rounded to whole cents **half up** (a
  half cent rounds away from zero) and only at the points named below, never earlier.
* `round_cents(value) -> int`: that rounding.
* `pro_rata(cents_per_hour, minutes, multiplier="1") -> int`:
  `round_cents(cents_per_hour * minutes * multiplier / 60)`.
* `parse_money(text) -> int` accepts an optional leading `-`, an optional `$`, thousands commas
  and at most two decimals (`"$1,234.5"` -> 123450); anything else is a `ValueError`. `format_cents(-5) == "-$0.05"`.

## Shifts and timesheets (`payroll.timesheet`)

* `Shift(start, end, breaks=())`: naive `datetime`s on whole minutes; `end` must be after
  `start`. `breaks` is a sequence of `(start, end)` pairs that lie inside the shift (touching
  its ends is allowed) and do not overlap each other (touching is allowed). They are stored as
  a tuple sorted by start. Anything else is a `ValueError`.
* `Shift.workday` is the calendar date on which the shift **starts**. The whole shift belongs
  to that workday for overtime purposes, even when it runs past midnight.
* `Shift.worked_minutes()` is the length of the shift minus its breaks;
  `Shift.worked_intervals()` lists the worked `(start, end)` pieces chronologically.
* `week_of(day, week_start=0) -> date`: the first day of the workweek that contains `day`,
  i.e. the latest date on or before `day` whose weekday is `week_start` (0 = Monday ... 6 =
  Sunday). A workweek is the seven days starting there.
* `parse_timesheet(text) -> list[Shift]`, one shift per non-blank line, in file order. `#`
  starts a comment. Line format: `YYYY-MM-DD HH:MM-HH:MM` followed by zero or more
  `break HH:MM-HH:MM`. A shift end at or before the start time is on the next day (so
  `22:00-06:00` is 8 hours and `09:00-09:00` is 24 hours). A break starts at the first
  occurrence of its start time at or after the shift start, and ends at the first occurrence of
  its end time after the break start.

## Overtime (`payroll.overtime`)

`OvertimeRules(daily_regular=480, daily_double=720, weekly_regular=2400, week_start=0)`, all
thresholds in minutes; `None` switches that rule off.

* **Daily rule** (`classify_day(minutes, rules) -> (regular, overtime, double)`): of the minutes
  worked on one workday (all shifts of that workday added up), those beyond `daily_double` are
  double time, then of the rest the first `daily_regular` are regular and the remainder is
  overtime. With `daily_regular=None` there is no daily overtime; with `daily_double=None`
  there is no double time.
* **Weekly rule**: within each workweek, the workdays are taken in date order and their
  *regular* minutes (after the daily rule) are counted. Regular minutes beyond `weekly_regular`
  in that count become overtime, on the workday where they occur. Minutes that are already
  overtime or double time under the daily rule do not count towards `weekly_regular` and are
  never changed by the weekly rule.
* `classify_weeks(shifts, rules) -> list[WeekHours]`, sorted by `week_start`. Each `WeekHours`
  has `week_start` (the date returned by `week_of`), `days` (a `DayHours(day, worked, regular,
  overtime, double)` for every workday with at least one shift, in date order, after both rules)
  and the sums `worked`, `regular`, `overtime`, `double`.
* `period_totals(shifts, rules) -> dict` with keys `worked`, `regular`, `overtime`, `double`
  summed over all weeks.

## Differentials (`payroll.differentials`)

`Differentials(night_cents_per_hour=0, weekend_cents_per_hour=0, night_start=time(22, 0),
night_end=time(6, 0))`.

* Every worked minute (breaks excluded) is looked at on its own, by the clock time and the
  calendar date at which **that minute** starts, not the shift's workday.
* It is a night minute when its clock time is in `[night_start, night_end)` (the window wraps
  past midnight when `night_start > night_end`), and a weekend minute when its date is a
  Saturday or Sunday.
* A minute qualifies for a category only if that category's rate is above 0. A minute that
  qualifies for both is paid only once, under the category with the higher rate; on equal
  rates it counts as weekend. Differentials are flat extras: overtime multipliers never apply
  to them.
* `differential_minutes(shifts, diffs) -> {"night": n, "weekend": m}` counts minutes by the
  category they are paid under; `differential_pay(shifts, diffs)` gives
  `{"night": pro_rata(night rate, n), "weekend": pro_rata(weekend rate, m)}`.

## Tax (`payroll.tax`)

* `Bracket(upto, rate)`: annual income up to and including `upto` cents (above the previous
  bracket's `upto`) is taxed at `rate`. Exactly one bracket has `upto=None` (the top one).
  Brackets may be passed in any order. No `upto=None` bracket, more than one, or duplicate
  bounds are a `ValueError`.
* `annual_tax(income_cents, brackets) -> int`: the exact sum over the bracket slices, rounded
  half up to a cent once.
* `period_tax(taxable_cents, brackets, periods_per_year) -> int`: annualise by multiplying the
  period's taxable pay by `periods_per_year`, compute the **exact** annual tax on that, divide by
  `periods_per_year` and round half up to a cent. That is the only rounding step.
* `marginal_rate(income_cents, brackets) -> Decimal`: the rate of the bracket containing
  `income_cents` (a bound belongs to the bracket it closes).

## Pay lines, deductions and the payslip (`payroll.payslip`)

* `pay_lines(shifts, cents_per_hour, rules, diffs, overtime_multiplier="1.5",
  double_multiplier="2") -> list[PayLine]`. `PayLine(kind, minutes, cents_per_hour, amount)`
  in the fixed order `regular`, `overtime`, `double`, `night`, `weekend`; a kind with zero
  minutes is left out. Minutes come from `period_totals` and `differential_minutes`;
  `cents_per_hour` is the base rate times the multiplier (or the differential rate) as a
  `Decimal`, and `amount = pro_rata(cents_per_hour, minutes)`, so each line is rounded once.
* `Deduction(name, pre_tax, percent=None, fixed_cents=None, per_period_cap=None,
  annual_cap=None)`: exactly one of `percent` (of gross pay, e.g. `"5"` for 5 %) and
  `fixed_cents`.
* `deduction_amounts(gross_cents, deductions, available_cents=None, ytd=None) ->
  (amounts, new_ytd)`. Deductions are taken in the given order. Each amount is
  `round_cents(gross * percent / 100)` or `fixed_cents`, then limited to `per_period_cap`, then
  to what is left of `annual_cap` given the year-to-date total `ytd.get(name, 0)` (never below
  0), then to what is still available (`available_cents`, default `gross_cents`, reduced by each
  earlier deduction in the call). `amounts` maps each name to its amount in order. `new_ytd` is a
  new dict: every entry of `ytd` plus each deduction's amount added to its name. Calls never
  modify the `ytd` passed in, and a call without `ytd` behaves like a call with `{}`. Duplicate
  names are a `ValueError`.
* `compute_payslip(shifts, cents_per_hour, *, rules, diffs, brackets=None,
  periods_per_year=52, deductions=(), ytd=None, overtime_multiplier="1.5",
  double_multiplier="2") -> Payslip(lines, gross, pre_tax, taxable, tax, post_tax, net, ytd)`:
  `gross` is the sum of the line amounts; pre-tax deductions (in their given order, available =
  gross) give `pre_tax`; `taxable = gross - sum(pre_tax)`; `tax = period_tax(taxable, brackets,
  periods_per_year)` (0 without brackets); post-tax deductions (available = taxable - tax) give
  `post_tax`; `net = taxable - tax - sum(post_tax)`. `ytd` is the year-to-date dict after both
  groups, built from the `ytd` argument as `deduction_amounts` does. Like `deduction_amounts`,
  it never modifies its arguments, and repeated calls with equal arguments give equal payslips.
  Duplicate deduction names (across both groups) are a `ValueError`.

Run the tests with `python -m unittest discover -s tests -t .`.
