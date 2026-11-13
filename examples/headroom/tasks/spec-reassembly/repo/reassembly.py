"""Datagram reassembly buffer. See the task description for the specification."""
from __future__ import annotations


class ReassemblyError(ValueError):
    """Invalid argument."""


class Reassembler:
    def __init__(self, timeout: int, max_bytes: int) -> None:
        self.expired: list[str] = []
        self.evicted: list[str] = []
        self.poisoned: list[str] = []
        raise NotImplementedError

    def receive(self, tick: int, msg_id: str, offset: int, data: bytes, more: bool) -> bytes | None:
        raise NotImplementedError

    def advance(self, tick: int) -> None:
        raise NotImplementedError

    def pending(self) -> list[str]:
        raise NotImplementedError
