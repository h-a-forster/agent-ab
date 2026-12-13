"""First-expired-first-out pick allocation.

See README.md for the rules.
"""

import heapq


def _is_int(value):
    return type(value) is int


def _validate(lots, events):
    seen = set()
    for lot_id, sku, qty, expiry in lots:
        if type(lot_id) is not str or lot_id in seen:
            raise ValueError(f"bad or duplicate lot id {lot_id!r}")
        seen.add(lot_id)
        if not _is_int(qty) or qty < 0 or not _is_int(expiry):
            raise ValueError(f"bad lot {lot_id!r}")
    last_day = None
    for event in events:
        kind = event[0]
        if kind == "order":
            _, order_id, day, sku, qty, mode = event
            if not _is_int(qty) or qty < 1 or mode not in ("all", "partial"):
                raise ValueError(f"bad order {order_id!r}")
        elif kind == "receive":
            _, lot_id, day, sku, qty, expiry = event
            if type(lot_id) is not str or lot_id in seen:
                raise ValueError(f"bad or duplicate lot id {lot_id!r}")
            seen.add(lot_id)
            if not _is_int(qty) or qty < 0 or not _is_int(expiry):
                raise ValueError(f"bad lot {lot_id!r}")
        else:
            raise ValueError(f"unknown event kind {kind!r}")
        if not _is_int(day) or (last_day is not None and day < last_day):
            raise ValueError("event days must be ints in non-decreasing order")
        last_day = day


class _Sku:
    """Usable lots of one sku: a heap of (expiry, remaining, lot_id, lot index) entries and
    the total remaining of the lots not yet dropped as expired. An entry is stale when the
    lot's remaining quantity has changed since it was pushed."""

    __slots__ = ("heap", "total")

    def __init__(self):
        self.heap = []
        self.total = 0


def allocate(lots, events):
    """Allocate picks for orders from lots, first expired first out.

    Returns (picks, stock): picks has one (order_id, [(lot_id, qty), ...], shortfall) per
    order event; stock lists (lot_id, remaining) for every lot, initial lots first, then
    received lots in the order they arrived.
    """
    lots = [list(lot) for lot in lots]
    events = list(events)
    _validate(lots, events)
    skus = {}

    def add(index):
        lot_id, sku, qty, expiry = lots[index]
        if qty <= 0:
            return
        state = skus.get(sku)
        if state is None:
            state = skus[sku] = _Sku()
        heapq.heappush(state.heap, (expiry, qty, lot_id, index))
        state.total += qty

    for index in range(len(lots)):
        add(index)
    picks = []
    for event in events:
        if event[0] == "receive":
            _, lot_id, _, sku, qty, expiry = event
            lots.append([lot_id, sku, qty, expiry])
            add(len(lots) - 1)
            continue
        _, order_id, day, sku, qty, mode = event
        state = skus.get(sku)
        if state is None:
            picks.append((order_id, [], qty))
            continue
        heap = state.heap
        # Drop stale entries and lots that have expired (days never decrease).
        while heap:
            expiry, remaining, _, index = heap[0]
            if lots[index][2] != remaining:
                heapq.heappop(heap)
            elif expiry < day:
                heapq.heappop(heap)
                state.total -= remaining
            else:
                break
        if mode == "all" and state.total < qty:
            picks.append((order_id, [], qty))
            continue
        need = qty
        taken = []
        while need and heap:
            expiry, remaining, lot_id, index = heapq.heappop(heap)
            if lots[index][2] != remaining:
                continue  # stale
            n = need if need < remaining else remaining
            need -= n
            left = remaining - n
            lots[index][2] = left
            state.total -= n
            taken.append((lot_id, n))
            if left:
                heapq.heappush(heap, (expiry, left, lot_id, index))
        picks.append((order_id, taken, need))
    return picks, [(lot[0], lot[2]) for lot in lots]
