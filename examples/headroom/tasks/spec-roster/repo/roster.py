"""Weekly shift-assignment policy. See the task description for the specification."""
from __future__ import annotations

from dataclasses import dataclass


class RosterError(ValueError):
    """Invalid workers, shifts or bans."""


@dataclass(frozen=True)
class Worker:
    id: str
    skills: frozenset[str]
    max_hours: int
    max_shifts: int
    seniority: int = 0
    lead: bool = False
    unavailable: frozenset[int] = frozenset()
    preferred: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Shift:
    id: str
    day: int
    start: int
    end: int
    skill: str
    need: int
    lead: bool = False


@dataclass(frozen=True)
class Roster:
    assignments: dict[str, list[str]]
    unfilled: list[tuple[str, int, str]]
    hours: dict[str, int]


def build(workers: list[Worker], shifts: list[Shift], bans: list[tuple[str, str]] = ()) -> Roster:
    raise NotImplementedError
