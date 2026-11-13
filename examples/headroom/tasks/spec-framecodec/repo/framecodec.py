"""TLF/1 framing protocol. See the task description for the specification."""
from __future__ import annotations


class FrameError(ValueError):
    """Malformed frame or stream."""


def rle_encode(data: bytes) -> bytes:
    raise NotImplementedError


def rle_decode(data: bytes) -> bytes:
    raise NotImplementedError


def encode(channel: int, data: bytes, *, max_payload: int = 65535, compress: bool = False) -> bytes:
    raise NotImplementedError


class Decoder:
    def __init__(self) -> None:
        self.skipped = 0
        self.bad_frames = 0

    def feed(self, data: bytes) -> list[tuple[int, bytes]]:
        raise NotImplementedError

    def finish(self) -> None:
        raise NotImplementedError
