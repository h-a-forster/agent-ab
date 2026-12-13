"""League table. See the task description for the specification."""
from __future__ import annotations

from dataclasses import dataclass


class LeagueError(ValueError):
    """Malformed results file."""


@dataclass(frozen=True)
class Row:
    team: str
    played: int
    won: int
    drawn: int
    lost: int
    gf: int
    ga: int
    gd: int
    points: int


def standings(text: str) -> list[Row]:
    raise NotImplementedError
