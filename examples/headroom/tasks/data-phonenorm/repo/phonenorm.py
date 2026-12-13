"""Normalise hand-typed phone numbers for calling code 293.

See the task description for the rules. Public API: `Phone`, `PhoneError`, `normalize`,
`dedupe`.
"""
from __future__ import annotations

from dataclasses import dataclass


class PhoneError(ValueError):
    pass


@dataclass(frozen=True)
class Phone:
    e164: str | None
    kind: str
    national: str
    extension: str | None


def normalize(raw, default_area=None):
    raise NotImplementedError


def dedupe(raws, default_area=None):
    raise NotImplementedError
