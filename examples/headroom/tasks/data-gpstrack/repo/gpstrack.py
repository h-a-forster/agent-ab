"""Turn a GPS receiver log into cleaned track points and segments.

See the task description for the rules. Public API: `Point`, `Segment`, `Track`,
`parse_track`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Point:
    time: datetime
    lat: float
    lon: float
    speed: float | None = None
    course: float | None = None
    alt: float | None = None
    sats: int | None = None
    hdop: float | None = None


@dataclass(frozen=True)
class Segment:
    start: datetime
    end: datetime
    points: int
    distance: float


@dataclass
class Track:
    points: list = field(default_factory=list)
    segments: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def parse_track(text):
    raise NotImplementedError
