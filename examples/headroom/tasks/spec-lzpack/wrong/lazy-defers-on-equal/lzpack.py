"""LZB1 compression format. See the task description for the specification."""
from __future__ import annotations

MAGIC = b"LZB1"


class LzError(ValueError):
    """Invalid compressed stream."""


def _longest(data, i):
    n = len(data)
    best_len, best_d = 0, 0
    cap = min(130, n - i)
    for d in range(1, min(i, 65536) + 1):
        L = 0
        while L < cap and data[i + L] == data[i - d + L]:
            L += 1
        if L > best_len:
            best_len, best_d = L, d
            if L == cap:
                break
    return best_len, best_d


def compress(data: bytes) -> bytes:
    data = bytes(data)
    n = len(data)
    out = bytearray(MAGIC + n.to_bytes(4, "big"))
    lit = bytearray()

    def flush():
        if lit:
            out.append(len(lit) - 1)
            out.extend(lit)
            lit.clear()

    i = 0
    while i < n:
        L, d = _longest(data, i)
        if L >= 3 and i + 1 < n and _longest(data, i + 1)[0] >= L:
            L = 0
        if L >= 3:
            flush()
            if L <= 10 and d <= 2048:
                out.append(0x40 | ((L - 3) << 3) | ((d - 1) >> 8))
                out.append((d - 1) & 0xFF)
            else:
                out.append(0x80 | (L - 3))
                out.extend((d - 1).to_bytes(2, "big"))
            i += L
        else:
            lit.append(data[i])
            i += 1
            if len(lit) == 64:
                flush()
    flush()
    return bytes(out)


def decompress(blob: bytes) -> bytes:
    if not isinstance(blob, bytes) or len(blob) < 8 or blob[:4] != MAGIC:
        raise LzError("bad header")
    total = int.from_bytes(blob[4:8], "big")
    out = bytearray()
    i, n = 8, len(blob)
    while i < n:
        c = blob[i]
        if c < 0x40:
            k = c + 1
            if i + 1 + k > n:
                raise LzError("truncated literal")
            if len(out) + k > total:
                raise LzError("too long")
            out += blob[i + 1:i + 1 + k]
            i += 1 + k
            continue
        if c < 0x80:
            if i + 2 > n:
                raise LzError("truncated match")
            L = ((c >> 3) & 7) + 3
            d = (((c & 7) << 8) | blob[i + 1]) + 1
            i += 2
        else:
            if i + 3 > n:
                raise LzError("truncated match")
            L = (c & 0x7F) + 3
            d = int.from_bytes(blob[i + 1:i + 3], "big") + 1
            i += 3
        if d > len(out):
            raise LzError("distance too far")
        if len(out) + L > total:
            raise LzError("too long")
        for _ in range(L):
            out.append(out[-d])
    if len(out) != total:
        raise LzError("too short")
    return bytes(out)
