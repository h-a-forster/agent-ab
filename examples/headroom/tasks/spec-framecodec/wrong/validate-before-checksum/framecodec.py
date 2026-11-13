"""TLF/1 framing protocol. See the task description for the specification."""
from __future__ import annotations

MAGIC = 0xA5
FIN, COMPRESSED, HAS_CHANNEL, RESERVED = 0x01, 0x02, 0x04, 0x08


class FrameError(ValueError):
    """Malformed frame or stream."""


def _varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _fletcher(data: bytes) -> bytes:
    s1 = s2 = 0
    for b in data:
        s1 = (s1 + b) % 255
        s2 = (s2 + s1) % 255
    return bytes([s2, s1])


def rle_encode(data: bytes) -> bytes:
    out = bytearray()
    lit = bytearray()

    def flush():
        if lit:
            out.append(len(lit) - 1)
            out.extend(lit)
            lit.clear()

    i, n = 0, len(data)
    while i < n:
        r = 1
        while i + r < n and r < 130 and data[i + r] == data[i]:
            r += 1
        if r >= 3:
            flush()
            out.append(0x80 + r - 3)
            out.append(data[i])
            i += r
        else:
            lit.append(data[i])
            i += 1
            if len(lit) == 128:
                flush()
    flush()
    return bytes(out)


def rle_decode(data: bytes) -> bytes:
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        c = data[i]
        if c < 0x80:
            k = c + 1
            if i + 1 + k > n:
                raise FrameError("truncated literal")
            out.extend(data[i + 1:i + 1 + k])
            i += 1 + k
        else:
            if i + 1 >= n:
                raise FrameError("truncated repeat")
            out.extend(bytes([data[i + 1]]) * (c - 0x80 + 3))
            i += 2
    return bytes(out)


def encode(channel: int, data: bytes, *, max_payload: int = 65535, compress: bool = False) -> bytes:
    if type(channel) is not int or not 0 <= channel <= 0xFFFFFFFF:
        raise ValueError("bad channel")
    if type(max_payload) is not int or not 1 <= max_payload <= 65535:
        raise ValueError("bad max_payload")
    body = rle_encode(bytes(data)) if compress else bytes(data)
    chunks = [body[i:i + max_payload] for i in range(0, len(body), max_payload)] or [b""]
    out = bytearray()
    for k, chunk in enumerate(chunks):
        flags = 0x10
        if k == len(chunks) - 1:
            flags |= FIN
        if compress:
            flags |= COMPRESSED
        head = bytearray([flags])
        if channel:
            head[0] |= HAS_CHANNEL
            head += _varint(channel)
        head += _varint(len(chunk))
        covered = bytes(head) + chunk
        out.append(MAGIC)
        out += covered
        out += _fletcher(covered)
    return bytes(out)


class _More(Exception):
    pass


class Decoder:
    def __init__(self) -> None:
        self.skipped = 0
        self.bad_frames = 0
        self._buf = bytearray()
        self._pending: dict[int, tuple[bool, bytearray]] = {}
        self._broken = False

    def _read_varint(self, pos):
        value, shift, start = 0, 0, pos
        while True:
            if pos >= len(self._buf):
                raise _More
            b = self._buf[pos]
            value |= (b & 0x7F) << shift
            pos += 1
            if not b & 0x80:
                break
            if pos - start == 5:
                raise FrameError("varint too long")
            shift += 7
        n = pos - start
        minimal = n == 1 or self._buf[pos - 1] != 0
        return value, pos, minimal

    def feed(self, data: bytes) -> list[tuple[int, bytes]]:
        if self._broken:
            raise FrameError("decoder is broken")
        self._buf += data
        try:
            return self._run()
        except FrameError:
            self._broken = True
            raise

    def _run(self):
        out = []
        buf = self._buf
        while True:
            i = 0
            while i < len(buf) and buf[i] != MAGIC:
                i += 1
            self.skipped += i
            del buf[:i]
            if not buf:
                return out
            try:
                if len(buf) < 2:
                    raise _More
                flags = buf[1]
                pos = 2
                channel, ch_min = 0, True
                if flags & HAS_CHANNEL:
                    channel, pos, ch_min = self._read_varint(pos)
                length, pos, len_min = self._read_varint(pos)
                if length > 65535:
                    raise FrameError("length too large")
                end = pos + length
                if len(buf) < end + 2:
                    raise _More
            except _More:
                return out
            covered = bytes(buf[1:end])
            payload = bytes(buf[pos:end])
            ok = _fletcher(covered) == bytes(buf[end:end + 2])
            del buf[:end + 2]
            if flags >> 4 != 1 or flags & RESERVED:
                raise FrameError("invalid frame")
            if not ok:
                self.bad_frames += 1
                continue
            if flags >> 4 != 1 or flags & RESERVED or not ch_min or not len_min:
                raise FrameError("invalid frame")
            if channel > 0xFFFFFFFF or (flags & HAS_CHANNEL and channel == 0):
                raise FrameError("invalid channel")
            comp = bool(flags & COMPRESSED)
            if channel in self._pending:
                pcomp, acc = self._pending[channel]
                if pcomp != comp:
                    raise FrameError("mixed compression")
            else:
                acc = bytearray()
                self._pending[channel] = (comp, acc)
            acc += payload
            if flags & FIN:
                del self._pending[channel]
                msg = bytes(acc)
                out.append((channel, rle_decode(msg) if comp else msg))

    def finish(self) -> None:
        if self._broken:
            raise FrameError("decoder is broken")
        if self._buf or self._pending:
            self._broken = True
            raise FrameError("unexpected end of stream")
