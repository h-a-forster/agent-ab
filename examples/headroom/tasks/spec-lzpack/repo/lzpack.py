"""LZB1 compression format. See the task description for the specification."""
from __future__ import annotations


class LzError(ValueError):
    """Invalid compressed stream."""


def compress(data: bytes) -> bytes:
    raise NotImplementedError


def decompress(blob: bytes) -> bytes:
    raise NotImplementedError
