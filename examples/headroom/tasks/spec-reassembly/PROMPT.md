Implement the datagram reassembly buffer below in `reassembly.py` (a stub now). Follow the
specification exactly; everything in it is checked. Standard library only.

## Interface

```python
class ReassemblyError(ValueError): ...

class Reassembler:
    expired: list[str]     # ids discarded by timeout, in the order discarded
    evicted: list[str]     # ids discarded to make room, in the order discarded
    poisoned: list[str]    # ids discarded for inconsistent fragments, in the order discarded

    def __init__(self, timeout: int, max_bytes: int) -> None: ...
    def receive(self, tick: int, msg_id: str, offset: int, data: bytes,
                more: bool) -> bytes | None: ...
    def advance(self, tick: int) -> None: ...
    def pending(self) -> list[str]: ...
```

## Model

A datagram is sent as fragments. Each fragment carries the datagram's `msg_id`, the byte
`offset` of its `data` within the datagram, and `more`: `False` only on the final fragment,
which fixes the datagram's total length `L = offset + len(data)`. Fragments may arrive in any
order, duplicated or overlapping. The buffer holds **incomplete** datagrams, each with the tick
at which it was created and the set of byte positions received so far. **Buffered bytes** is the
total number of received byte positions over all incomplete datagrams.

Time is an integer `tick`. Every `receive`/`advance` call passes the current tick, which must be
`>= 0` and not smaller than the tick of any earlier call.

## Arguments

`timeout` and `max_bytes` must be ints `>= 1`. `tick` and `offset` must be ints `>= 0`,
`msg_id` a non-empty `str`, `data` a `bytes` object and `more` a `bool`. (`bool` is not accepted
where an int is required.) Any violation, including a tick going backwards, raises
`ReassemblyError` and leaves the state unchanged.

## `advance(tick)`

Sets the current tick and **expires** every incomplete datagram created at tick `c` with
`tick - c >= timeout`: it is discarded and its id appended to `expired`. Several datagrams
expiring in the same call are appended in creation order. `advance` also ends every **block**
(see poisoning) whose end tick is `<= tick`.

## `receive(tick, msg_id, offset, data, more)`

Steps, in order:

1. Validate the arguments (above).
2. `advance(tick)`.
3. If `msg_id` is blocked, the fragment is dropped: return `None`.
4. A fragment with empty `data` and `more=True` is ignored completely (it does not create a
   datagram): return `None`.
5. Look up the incomplete datagram with this id, or create one (created at the current tick;
   creation order is the order of creation).
6. **Consistency.** The datagram is **poisoned** if any of these hold: the fragment is final
   (`more=False`) and the datagram already has a total length different from
   `offset + len(data)`; the datagram has (or this fragment sets) a total length `L`, and the
   fragment or any byte already received lies at position `>= L`; a byte of the fragment lies at
   a position already received with a different value. A poisoned datagram is discarded (its
   bytes are no longer buffered), its id is appended to `poisoned`, and the id is **blocked**
   until tick `c + timeout` (exclusive), where `c` is the datagram's creation tick: fragments for
   a blocked id are dropped (step 3). Return `None`.
7. **Capacity.** Let `n` be the number of byte positions of the fragment not yet received for
   this datagram. If buffered bytes plus `n` exceeds `max_bytes`, evict other incomplete
   datagrams, oldest creation first, one at a time, appending each id to `evicted`, until it
   fits. If it does not fit even when no other datagram is left, the fragment is dropped
   (nothing about it is recorded, not even a total length from a final fragment); if this
   fragment created the datagram in step 5, that datagram is discarded too (it is not recorded
   in any list). Return `None`.
8. Store the fragment's new bytes (bytes already received are kept as they are) and its total
   length if final. If the total length is known and every position `0 .. L-1` has been
   received, the datagram is complete: remove it from the buffer and return its `L` bytes.
   Otherwise return `None`.

A completed, expired, evicted or poisoned id that is not blocked can be used again by a later
fragment, which creates a new datagram.

`pending()` returns the ids of the incomplete datagrams in creation order.
