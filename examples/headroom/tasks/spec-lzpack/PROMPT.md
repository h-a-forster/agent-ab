Implement the LZB1 compression format in `lzpack.py` (a stub now): `compress` must produce
exactly the bytes specified below, and `decompress` must decode any valid stream and reject
invalid ones. Follow the specification exactly; everything in it is checked. Standard library
only. Inputs in the checks are at most a few kilobytes, so a straightforward search is fine.

## Interface

```python
class LzError(ValueError): ...

def compress(data: bytes) -> bytes: ...
def decompress(blob: bytes) -> bytes: ...
```

## Stream layout

`"LZB1"` (4 ASCII bytes), then the decompressed length as a 4-byte big-endian unsigned
integer, then a sequence of tokens. Each token starts with a control byte `c`:

| `c` | token | meaning |
|---|---|---|
| `0x00`-`0x3F` | literal run | the next `c + 1` bytes (1-64) are copied to the output |
| `0x40`-`0x7F` | short match | length `((c >> 3) & 7) + 3` (3-10); one more byte `b`; distance `((c & 7) << 8 \| b) + 1` (1-2048) |
| `0x80`-`0xFF` | long match | length `(c & 0x7F) + 3` (3-130); two more bytes, a big-endian 16-bit `v`; distance `v + 1` (1-65536) |

A match with length `L` and distance `d` appends `L` bytes, one at a time, each equal to the
output byte `d` positions before it (so a match may overlap the bytes it is producing:
distance 1, length 5 after `a` gives `aaaaa`).

## `decompress(blob)`

Returns the decoded bytes. Raises `LzError` when: the blob is shorter than 8 bytes or does not
start with `LZB1`; a token is cut off (missing literal bytes or match bytes); a match's distance
exceeds the number of bytes produced so far; the output would grow beyond the header length; or
the tokens end with fewer bytes produced than the header length. `blob` that is not `bytes` is
also an `LzError`.

## `compress(data)`

Greedy parsing with one-step lazy evaluation, deterministic and checked byte for byte.

**Longest match at position `i`** (with `n = len(data)`): over all distances `d` with
`1 <= d <= min(i, 65536)`, the largest `L <= min(130, n - i)` such that
`data[i + k] == data[i - d + k]` for all `0 <= k < L` (this comparison may read bytes at or
beyond `i`, giving overlapping matches). If several distances reach that largest `L`, take the
smallest distance. A match is usable only if `L >= 3`.

**Parsing.** Start at `i = 0` with an empty literal buffer and repeat while `i < n`:

1. Find the longest match `(L, d)` at `i`.
2. If `L >= 3` and `i + 1 < n`, find the longest match `L2` at `i + 1` (same rules). If
   `L2 > L`, treat position `i` as a literal (step 4).
3. Otherwise, if `L >= 3`: flush the literal buffer, emit the match, and set `i += L`.
4. A literal: append `data[i]` to the literal buffer and set `i += 1`; if the buffer now holds
   64 bytes, flush it.

At the end, flush the buffer. **Flushing** emits the buffered bytes (if any) as one literal-run
token and empties the buffer. A match is emitted as a short match when `L <= 10` and
`d <= 2048`, otherwise as a long match.

Example: `compress(b"abcabcabcx")` is
`4C 5A 42 31 00 00 00 0A 02 61 62 63 58 02 00 78`.
