"""File-name ordering. See the task description for the specification."""
from __future__ import annotations


class SortError(ValueError):
    """Invalid name."""


def compare(a: str, b: str) -> int:
    raise NotImplementedError


def sort_names(names: list[str]) -> list[str]:
    raise NotImplementedError
