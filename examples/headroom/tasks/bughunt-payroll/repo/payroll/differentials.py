"""Night and weekend shift differentials."""

from dataclasses import dataclass
from datetime import time, timedelta

from .money import pro_rata

_MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class Differentials:
    """Extra pay in cents per hour for night and weekend minutes."""

    night_cents_per_hour: int = 0
    weekend_cents_per_hour: int = 0
    night_start: time = time(22, 0)
    night_end: time = time(6, 0)

    def __post_init__(self):
        if self.night_cents_per_hour < 0 or self.weekend_cents_per_hour < 0:
            raise ValueError("differential rates must not be negative")
        if self.night_start == self.night_end:
            raise ValueError("night window must not be empty")

    def is_night(self, clock: time) -> bool:
        if self.night_start < self.night_end:
            return self.night_start <= clock < self.night_end
        return clock >= self.night_start or clock < self.night_end


def _category(diffs: Differentials, night: bool, weekend: bool):
    night = night and diffs.night_cents_per_hour > 0
    weekend = weekend and diffs.weekend_cents_per_hour > 0
    if night and weekend:
        if diffs.night_cents_per_hour > diffs.weekend_cents_per_hour:
            return "night"
        return "weekend"
    if night:
        return "night"
    if weekend:
        return "weekend"
    return None


def differential_minutes(shifts, diffs: Differentials) -> dict:
    """Worked minutes paid under each differential: ``{"night": n, "weekend": m}``."""
    counts = {"night": 0, "weekend": 0}
    for shift in shifts:
        weekend = shift.workday.weekday() >= 5
        for start, end in shift.worked_intervals():
            t = start
            while t < end:
                cat = _category(diffs, diffs.is_night(t.time()), weekend)
                if cat is not None:
                    counts[cat] += 1
                t += _MINUTE
    return counts


def differential_pay(shifts, diffs: Differentials) -> dict:
    """Differential pay in cents: ``{"night": cents, "weekend": cents}``."""
    minutes = differential_minutes(shifts, diffs)
    return {
        "night": pro_rata(diffs.night_cents_per_hour, minutes["night"]),
        "weekend": pro_rata(diffs.weekend_cents_per_hour, minutes["weekend"]),
    }
