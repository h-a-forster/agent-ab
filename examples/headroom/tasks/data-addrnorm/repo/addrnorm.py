"""Normalise free-form postal addresses.

See the task description for the rules. Public API: `Address`, `AddressError`, `normalize`,
`format_address`, `dedupe`.
"""
from __future__ import annotations

from dataclasses import dataclass


class AddressError(ValueError):
    pass


@dataclass(frozen=True)
class Address:
    number: str
    street: str
    unit: str | None
    postcode: str
    city: str
    region: str


def normalize(text):
    raise NotImplementedError


def format_address(addr):
    raise NotImplementedError


def dedupe(texts):
    raise NotImplementedError
