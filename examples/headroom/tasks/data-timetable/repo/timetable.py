"""Read a printed bus timetable and answer questions about it.

See the task description for the rules. Public API: `TimetableError`, `Departure`,
`Connection`, `parse`, `departures`, `connections`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class TimetableError(ValueError):
    pass


@dataclass(frozen=True)
class Departure:
    time: datetime
    trip: int
    destination: str


@dataclass(frozen=True)
class Connection:
    trip: int
    depart: datetime
    arrive: datetime


def parse(text):
    raise NotImplementedError


def departures(tt, stop, day, holidays=frozenset()):
    raise NotImplementedError


def connections(tt, origin, dest, day, holidays=frozenset()):
    raise NotImplementedError
