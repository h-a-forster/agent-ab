Implement the TLF/1 framing protocol in `framecodec.py` (a stub now): an encoder and an
incremental decoder. Follow the specification exactly; everything in it is checked. Standard
library only.

## Interface

```python
class FrameError(ValueError): ...

def rle_encode(data: bytes) -> bytes: ...
def rle_decode(data: bytes) -> bytes: ...           # FrameError on malformed input
def encode(channel: int, data: bytes, *, max_payload: int = 65535,
           compress: bool = False) -> bytes: ...

class Decoder:
    skipped: int        # garbage bytes skipped between frames
    bad_frames: int     # frames dropped for a checksum mismatch
    def feed(self, data: bytes) -> list[tuple[int, bytes]]: ...
    def finish(self) -> None: ...
```

## Building blocks

**Varint**: unsigned LEB128. Seven bits per byte, least significant group first; the high bit
(0x80) of a byte is set when another byte follows. An encoder always writes the minimal form (0 is
the single byte `00`). A varint is *minimal* when it is a single byte or its last byte is not
`00`. At most 5 bytes may be used.

**Checksum**: Fletcher-16 over a byte string: `s1 = s2 = 0`; for each byte `b`:
`s1 = (s1 + b) % 255`, then `s2 = (s2 + s1) % 255`. It is written as two bytes, `s2` then `s1`.

**RLE** (the compression format) is a sequence of tokens:

- a control byte `c < 0x80` followed by `c + 1` literal bytes;
- a control byte `c >= 0x80` followed by one byte that is repeated `c - 0x80 + 3` times
  (3 to 130 times).

`rle_decode` raises `FrameError` when a token is cut short (missing literal bytes or a missing
repeated byte). Empty input decodes to `b""`.

`rle_encode` is deterministic and its exact output is checked. Walk the input left to right
with a pending literal buffer. At position `i`, let `r` be the number of consecutive bytes equal
to `data[i]` starting at `i`, capped at 130. If `r >= 3`: flush the literal buffer (if
non-empty) as one literal token, emit a repeat token for `r` bytes, and advance by `r`.
Otherwise append `data[i]` to the literal buffer and advance by 1; whenever the buffer reaches
128 bytes, flush it immediately. At the end, flush the buffer if non-empty. Empty input encodes
to `b""`.

## Frame layout

```
A5 | flags | [channel varint] | length varint | payload (length bytes) | checksum (2 bytes)
```

`flags`: the high nibble is the version, which must be 1. Low nibble bits: `0x01` FIN (last
fragment of a message), `0x02` COMPRESSED, `0x04` HAS_CHANNEL, `0x08` reserved (must be 0).
The channel varint is present only when HAS_CHANNEL is set; otherwise the channel is 0. The
checksum covers every byte from `flags` through the end of the payload (not the `A5`).

## Encoder

`encode(channel, data, max_payload=65535, compress=False)` returns the frames of one message
concatenated. `ValueError` (it may be a `FrameError`) unless `channel` is an int in
`0..2**32-1` and `max_payload` an int in `1..65535` (`bool` is not an int here). The body is
`rle_encode(data)` when `compress` is true, else `data`. The body is cut into consecutive chunks
of `max_payload` bytes (the last may be shorter); an empty body gives one frame with an empty
payload. Each chunk becomes one frame: version 1; FIN only on the last frame; COMPRESSED on every
frame when `compress` is true; HAS_CHANNEL (and the channel varint) only when `channel != 0`;
minimal varints.

Example: `encode(0, b"hi")` is `A5 11 02 68 69 84 E4`.

## Decoder

`Decoder()` starts with `skipped = 0`, `bad_frames = 0`. `feed(data)` appends bytes to an
internal buffer and returns the messages completed by them as `(channel, message_bytes)`, in
the order they complete; data may be split across `feed` calls at any byte boundary, including
inside a varint or the checksum.

Decoding loop:

1. **Between frames**, every byte other than `A5` is discarded and counted in `skipped`.
2. At an `A5`, read `flags`, the channel varint (if HAS_CHANNEL) and the length varint. If a
   varint's fifth byte still has its high bit set, or the length's value exceeds 65535, raise
   `FrameError` at once (before any checksum is available).
3. Wait until the whole payload and the two checksum bytes are buffered.
4. If the checksum does not match, drop the whole frame (all of its bytes, including the `A5`),
   increment `bad_frames`, and continue after it. Nothing else about the frame is checked.
5. Otherwise the frame is validated, each failure a `FrameError`: version must be 1; the reserved
   bit must be 0; both varints must be minimal; the channel must be at most `2**32-1`;
   HAS_CHANNEL with channel value 0 is invalid.
6. The payload is appended to that channel's pending message. All frames of one message must
   agree on COMPRESSED; a frame whose COMPRESSED flag differs from the earlier frames of the
   pending message on its channel is a `FrameError`. Channels are independent: frames of
   different channels may interleave.
7. On FIN the message is complete: the concatenated payloads, passed through `rle_decode` when
   COMPRESSED (its `FrameError` propagates). The channel then has no pending message.

After `feed` (or `finish`) has raised `FrameError` once, the decoder is broken and every later
`feed` or `finish` call raises `FrameError`. Messages completed by the same `feed` call before
the error are lost.

`finish()` declares the end of the stream: it raises `FrameError` if a partial frame is buffered
(an `A5` was seen and its frame is incomplete) or any channel has a pending message without its
FIN frame; otherwise it returns `None`. Trailing garbage that is not an `A5` is not an error.
