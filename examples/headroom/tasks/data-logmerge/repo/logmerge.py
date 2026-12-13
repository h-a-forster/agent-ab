"""Merge log files written in three different formats into one timeline.

See the task description for the full rules. The public API is `Source`, `Record`,
`merge` and `render`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Source:
    name: str
    text: str
    utc_offset: timedelta = timedelta(0)
    year: int = 2024


@dataclass(frozen=True)
class Record:
    ts: datetime  # aware, UTC
    level: str
    source: str
    component: str
    message: str
    line: int


def merge(sources, min_level="TRACE"):
    """Return (records, errors). Not implemented yet."""
    raise NotImplementedError


def render(records):
    """Render records as text. Not implemented yet."""
    raise NotImplementedError
