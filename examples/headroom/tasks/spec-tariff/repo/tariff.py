"""Time-of-use electricity billing. See the task description for the specification."""
from __future__ import annotations

from dataclasses import dataclass


class TariffError(ValueError):
    """Invalid plan, readings or period."""


@dataclass(frozen=True)
class Bill:
    total_cents: int
    wh_by_band: dict[str, int]
    days_capped: list[int]
    unmetered_minutes: int
    minimum_applied: bool


def bill(plan: dict, readings: list[tuple[int, int, int]], days: int) -> Bill:
    raise NotImplementedError
