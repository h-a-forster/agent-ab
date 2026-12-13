"""Shifts, workdays, workweeks and the plain-text timesheet format."""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta


def _check_minute(dt: datetime) -> None:
    if not isinstance(dt, datetime):
        raise TypeError("expected datetime, got %s" % type(dt).__name__)
    if dt.tzinfo is not None:
        raise ValueError("shift times must be naive local times")
    if dt.second or dt.microsecond:
        raise ValueError("shift times must be whole minutes: %s" % dt)


def _minutes(a: datetime, b: datetime) -> int:
    return int((b - a).total_seconds()) // 60


@dataclass(frozen=True)
class Shift:
    """One worked shift with optional unpaid breaks.

    ``breaks`` is a sequence of ``(start, end)`` datetimes inside the shift. They are stored
    sorted by start time as a tuple.
    """

    start: datetime
    end: datetime
    breaks: tuple = field(default=())

    def __post_init__(self):
        _check_minute(self.start)
        _check_minute(self.end)
        if self.end <= self.start:
            raise ValueError("shift must end after it starts")
        cleaned = []
        for b in self.breaks:
            b_start, b_end = b
            _check_minute(b_start)
            _check_minute(b_end)
            if b_end <= b_start:
                raise ValueError("break must end after it starts")
            if b_start < self.start or b_end > self.end:
                raise ValueError("break outside the shift")
            cleaned.append((b_start, b_end))
        cleaned.sort()
        for (_, prev_end), (nxt_start, _) in zip(cleaned, cleaned[1:]):
            if nxt_start < prev_end:
                raise ValueError("breaks overlap")
        object.__setattr__(self, "breaks", tuple(cleaned))

    @property
    def workday(self) -> date:
        """The workday the shift belongs to: the calendar date on which it starts."""
        return self.start.date()

    def worked_intervals(self) -> list:
        """The shift minus its breaks, as chronological ``(start, end)`` pairs."""
        out = []
        cursor = self.start
        for b_start, b_end in self.breaks:
            if b_start > cursor:
                out.append((cursor, b_start))
            cursor = max(cursor, b_end)
        if cursor < self.end:
            out.append((cursor, self.end))
        return out

    def worked_minutes(self) -> int:
        return sum(_minutes(a, b) for a, b in self.worked_intervals())


def week_of(day: date, week_start: int = 0) -> date:
    """First day of the workweek containing ``day``.

    ``week_start`` is a weekday number, 0 = Monday ... 6 = Sunday.
    """
    if not 0 <= week_start <= 6:
        raise ValueError("week_start must be 0..6")
    return day - timedelta(days=(day.weekday() - week_start) % 7)


def _parse_clock(text: str) -> time:
    hh, sep, mm = text.partition(":")
    if not sep or len(hh) != 2 or len(mm) != 2 or not (hh + mm).isdigit():
        raise ValueError("bad time: %r" % text)
    h, m = int(hh), int(mm)
    if h > 23 or m > 59:
        raise ValueError("bad time: %r" % text)
    return time(h, m)


def _parse_range(text: str):
    left, sep, right = text.partition("-")
    if not sep:
        raise ValueError("bad range: %r" % text)
    return _parse_clock(left), _parse_clock(right)


def _next_at(after: datetime, clock: time, strictly: bool) -> datetime:
    """First datetime at ``clock`` that is >= ``after`` (> when ``strictly``)."""
    candidate = datetime.combine(after.date(), clock)
    if candidate < after or (strictly and candidate == after):
        candidate += timedelta(days=1)
    return candidate


def parse_timesheet(text: str) -> list:
    """Parse the timesheet format described in README.md into a list of shifts."""
    shifts = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2 or len(parts) % 2:
            raise ValueError("line %d: expected DATE HH:MM-HH:MM [break HH:MM-HH:MM]..." % lineno)
        try:
            day = date.fromisoformat(parts[0])
        except ValueError:
            raise ValueError("line %d: bad date %r" % (lineno, parts[0])) from None
        s_clock, e_clock = _parse_range(parts[1])
        start = datetime.combine(day, s_clock)
        end = _next_at(start, e_clock, strictly=True)
        breaks = []
        rest = parts[2:]
        for i in range(0, len(rest), 2):
            if rest[i] != "break":
                raise ValueError("line %d: expected 'break', got %r" % (lineno, rest[i]))
            b_s, b_e = _parse_range(rest[i + 1])
            b_start = _next_at(start, b_s, strictly=False)
            b_end = _next_at(b_start, b_e, strictly=True)
            breaks.append((b_start, b_end))
        shifts.append(Shift(start, end, tuple(breaks)))
    return shifts
