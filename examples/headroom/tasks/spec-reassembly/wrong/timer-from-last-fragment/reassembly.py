"""Datagram reassembly buffer. See the task description for the specification."""
from __future__ import annotations


class ReassemblyError(ValueError):
    """Invalid argument."""


def _int(v, lo):
    return type(v) is int and v >= lo


class _Gram:
    __slots__ = ("created", "bytes", "length")

    def __init__(self, created):
        self.created = created
        self.bytes: dict[int, int] = {}
        self.length: int | None = None


class Reassembler:
    def __init__(self, timeout: int, max_bytes: int) -> None:
        self.expired: list[str] = []
        self.evicted: list[str] = []
        self.poisoned: list[str] = []
        if not _int(timeout, 1) or not _int(max_bytes, 1):
            raise ReassemblyError("bad configuration")
        self._timeout, self._max = timeout, max_bytes
        self._now = 0
        self._grams: dict[str, _Gram] = {}   # insertion order == creation order
        self._blocked: dict[str, int] = {}   # id -> end tick (exclusive)

    def _buffered(self):
        return sum(len(g.bytes) for g in self._grams.values())

    def _check_tick(self, tick):
        if not _int(tick, 0) or tick < self._now:
            raise ReassemblyError("bad tick")

    def advance(self, tick: int) -> None:
        self._check_tick(tick)
        self._now = tick
        for mid in [m for m, g in self._grams.items() if tick - g.created >= self._timeout]:
            del self._grams[mid]
            self.expired.append(mid)
        for mid in [m for m, end in self._blocked.items() if end <= tick]:
            del self._blocked[mid]

    def receive(self, tick: int, msg_id: str, offset: int, data: bytes, more: bool) -> bytes | None:
        self._check_tick(tick)
        if not isinstance(msg_id, str) or not msg_id or not _int(offset, 0) \
                or type(data) is not bytes or type(more) is not bool:
            raise ReassemblyError("bad fragment")
        self.advance(tick)
        if msg_id in self._blocked:
            return None
        if not data and more:
            return None
        g = self._grams.get(msg_id)
        created = g is None
        if created:
            g = _Gram(tick)
            self._grams[msg_id] = g
        end = offset + len(data)
        length = g.length
        bad = False
        if not more:
            if length is not None and length != end:
                bad = True
            length = end
        if not bad and length is not None:
            if end > length or any(p >= length for p in g.bytes):
                bad = True
        if not bad:
            for i, b in enumerate(data):
                old = g.bytes.get(offset + i)
                if old is not None and old != b:
                    bad = True
                    break
        if bad:
            del self._grams[msg_id]
            self.poisoned.append(msg_id)
            self._blocked[msg_id] = g.created + self._timeout
            return None
        n = sum(1 for i in range(len(data)) if offset + i not in g.bytes)
        if self._buffered() + n > self._max:
            for mid in [m for m in self._grams if m != msg_id]:
                if self._buffered() + n <= self._max:
                    break
                del self._grams[mid]
                self.evicted.append(mid)
            if self._buffered() + n > self._max:
                if created:
                    del self._grams[msg_id]
                return None
        for i, b in enumerate(data):
            g.bytes.setdefault(offset + i, b)
        g.length = length
        g.created = self._now
        if length is not None and len(g.bytes) == length:
            del self._grams[msg_id]
            return bytes(g.bytes[i] for i in range(length))
        return None

    def pending(self) -> list[str]:
        return list(self._grams)
