"""Clean raw sensor readings and aggregate them into time buckets.

See the task description for the rules. Public API: `Bucket`, `Report`, `process`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal


@dataclass(frozen=True)
class Bucket:
    start: datetime  # aware, UTC
    value: Decimal | None
    flag: str  # "m" measured, "i" interpolated, "-" missing


@dataclass
class Report:
    series: dict[str, list[Bucket]] = field(default_factory=dict)
    rejected: list[tuple[int, str]] = field(default_factory=list)


def process(text, start, end, bucket=timedelta(hours=1), max_gap=2):
    raise NotImplementedError
