"""Daily and weekly overtime classification (all figures in minutes)."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta


@dataclass(frozen=True)
class OvertimeRules:
    """Thresholds in minutes; ``None`` switches a rule off."""

    daily_regular: "int | None" = 480
    daily_double: "int | None" = 720
    weekly_regular: "int | None" = 2400
    week_start: int = 0

    def __post_init__(self):
        for name in ("daily_regular", "daily_double", "weekly_regular"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, int) or value < 0):
                raise ValueError("%s must be a non-negative int or None" % name)
        if (self.daily_regular is not None and self.daily_double is not None
                and self.daily_double < self.daily_regular):
            raise ValueError("daily_double must not be below daily_regular")
        if not 0 <= self.week_start <= 6:
            raise ValueError("week_start must be 0..6")


@dataclass
class DayHours:
    day: date
    worked: int = 0
    regular: int = 0
    overtime: int = 0
    double: int = 0


@dataclass
class WeekHours:
    week_start: date
    days: list = field(default_factory=list)

    @property
    def worked(self) -> int:
        return sum(d.worked for d in self.days)

    @property
    def regular(self) -> int:
        return sum(d.regular for d in self.days)

    @property
    def overtime(self) -> int:
        return sum(d.overtime for d in self.days)

    @property
    def double(self) -> int:
        return sum(d.double for d in self.days)


def classify_day(minutes: int, rules: OvertimeRules = OvertimeRules()):
    """Split one workday's worked minutes into ``(regular, overtime, double)``."""
    if minutes < 0:
        raise ValueError("negative minutes")
    double = 0
    if rules.daily_double is not None:
        double = max(0, minutes - rules.daily_double)
    rest = minutes - double
    if rules.daily_regular is not None:
        regular = min(rest, rules.daily_regular)
    else:
        regular = rest
    return regular, rest - regular, double


def _apply_weekly(days: list, rules: OvertimeRules) -> None:
    if rules.weekly_regular is None:
        return
    counted = 0
    for d in days:
        allowed = max(0, rules.weekly_regular - counted)
        if d.regular > allowed:
            excess = d.regular - allowed
            d.regular -= excess
            d.overtime += excess
        counted += d.regular


def classify_weeks(shifts, rules: OvertimeRules = OvertimeRules()) -> list:
    """Classify shifts into workweeks of workdays, applying daily then weekly rules."""
    per_day = defaultdict(int)
    for shift in shifts:
        per_day[shift.workday] += shift.worked_minutes()
    weeks = {}
    for day in sorted(per_day):
        first = day - timedelta(days=day.weekday() - rules.week_start)
        week = weeks.setdefault(first, WeekHours(first))
        regular, overtime, double = classify_day(per_day[day], rules)
        week.days.append(DayHours(day, per_day[day], regular, overtime, double))
    result = [weeks[k] for k in sorted(weeks)]
    for week in result:
        _apply_weekly(week.days, rules)
    return result


def period_totals(shifts, rules: OvertimeRules = OvertimeRules()) -> dict:
    """Totals over all weeks: ``{"worked", "regular", "overtime", "double"}`` minutes."""
    totals = {"worked": 0, "regular": 0, "overtime": 0, "double": 0}
    for week in classify_weeks(shifts, rules):
        totals["worked"] += week.worked
        totals["regular"] += week.regular
        totals["overtime"] += week.overtime
        totals["double"] += week.double
    return totals
