"""Uniform-price multi-unit auction. See the task description for the specification."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


class AuctionError(ValueError):
    """Malformed bids or arguments."""


@dataclass(frozen=True)
class Result:
    allocations: list[tuple[str, int]]
    clearing_price: Decimal | None
    unsold: int
    payments: dict[str, Decimal]


def clear(text: str, units: int, reserve: str = "0") -> Result:
    raise NotImplementedError
