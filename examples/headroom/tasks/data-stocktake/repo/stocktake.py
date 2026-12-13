"""Replay a warehouse movement journal lot by lot and compare it with a count sheet.

See the task description for the rules. Public API: `Variance`, `Result`, `reconcile`.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Variance:
    loc: str
    sku: str
    book: int
    counted: int | None
    diff: int | None


@dataclass
class Result:
    stock: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    count_errors: list = field(default_factory=list)
    variances: list = field(default_factory=list)
    expired: list = field(default_factory=list)


def reconcile(journal, counts, catalogue, as_of):
    raise NotImplementedError
