"""Parse the text export of a bank statement and check its running balance.

See the task description for the rules. Public API: `Transaction`, `Statement`,
`parse_statement`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    line: int
    date: date
    description: str
    amount: Decimal
    balance: Decimal | None


@dataclass
class Statement:
    opening: Decimal | None = None
    closing: Decimal | None = None
    transactions: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def parse_statement(text):
    raise NotImplementedError
