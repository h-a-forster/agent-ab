"""Decode simplified METAR weather reports.

See the task description for the rules. Public API: `MetarError`, `Wind`, `Layer`,
`Observation`, `decode`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class MetarError(ValueError):
    pass


@dataclass(frozen=True)
class Wind:
    direction: int | None
    speed: int
    gust: int | None
    variable: tuple[int, int] | None


@dataclass(frozen=True)
class Layer:
    cover: str
    height: int
    type: str | None


@dataclass(frozen=True)
class Observation:
    station: str
    time: datetime
    auto: bool
    corrected: bool
    wind: Wind | None
    visibility: int | None
    weather: tuple
    clouds: tuple
    ceiling: int | None
    temperature: int | None
    dew_point: int | None
    pressure: int | None
    category: str
    remarks: str | None


def decode(report, received):
    raise NotImplementedError
