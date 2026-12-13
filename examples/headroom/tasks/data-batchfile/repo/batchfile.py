"""Read and validate a fixed-width payment batch file.

See the task description for the rules. Public API: `Entry`, `Batch`, `ReadResult`,
`read_file`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Entry:
    line: int
    account: str
    name: str
    amount: Decimal
    value_date: date | None
    code: str
    reference: str


@dataclass
class Batch:
    batch_id: str | None
    date: date | None
    currency: str | None
    status: str
    entries: list = field(default_factory=list)
    errors: list = field(default_factory=list)


@dataclass
class ReadResult:
    batches: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def read_file(text):
    raise NotImplementedError
