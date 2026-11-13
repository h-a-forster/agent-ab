"""Price-time priority matching engine for a single instrument.

See README.md for the event and record formats and the matching rules.
"""

import heapq
from collections import deque


def _is_int(value):
    return type(value) is int


class _Order:
    __slots__ = ("oid", "trader", "side", "price", "qty", "alive")

    def __init__(self, oid, trader, side, price, qty):
        self.oid = oid
        self.trader = trader
        self.side = side
        self.price = price
        self.qty = qty
        self.alive = True


class _Side:
    """One side of the book: price levels (FIFO queues) plus a heap of level prices."""

    def __init__(self, is_bid):
        self.is_bid = is_bid
        self.levels = {}  # price -> [deque of _Order, live count]
        self.heap = []

    def add(self, order):
        level = self.levels.get(order.price)
        if level is None:
            level = [deque(), 0]
            self.levels[order.price] = level
            heapq.heappush(self.heap, -order.price if self.is_bid else order.price)
        level[0].append(order)
        level[1] += 1

    def discard(self, order):
        """Mark a live order dead (lazy removal from its queue)."""
        order.alive = False
        level = self.levels[order.price]
        level[1] -= 1
        if level[1] == 0:
            del self.levels[order.price]

    def best(self):
        """The first live order at the best price, or None."""
        heap = self.heap
        while heap:
            price = -heap[0] if self.is_bid else heap[0]
            level = self.levels.get(price)
            if level is None:
                heapq.heappop(heap)
                continue
            queue = level[0]
            while not queue[0].alive:
                queue.popleft()
            return queue[0]
        return None

    def snapshot(self):
        out = []
        for price in sorted(self.levels, reverse=self.is_bid):
            queue, count = self.levels[price]
            out.append((price, sum(o.qty for o in queue if o.alive), count))
        return out


def run(events):
    """Process `events` in order and return the records and the final book.

    Returns a dict with keys "records" (list of tuples), "bids" and "asks"
    (lists of (price, total_qty, order_count) tuples, best price first).
    """
    bids = _Side(True)
    asks = _Side(False)
    live = {}
    used_ids = set()
    records = []
    append = records.append

    def match(oid, trader, side, limit, qty):
        opposite = asks if side == "B" else bids
        while qty > 0:
            best = opposite.best()
            if best is None:
                break
            if limit is not None:
                if side == "B" and best.price > limit:
                    break
                if side == "S" and best.price < limit:
                    break
            if best.trader == trader:
                opposite.discard(best)
                del live[best.oid]
                append(("stp", best.oid, best.qty))
                continue
            fill = qty if qty < best.qty else best.qty
            if side == "B":
                append(("trade", oid, best.oid, best.price, fill))
            else:
                append(("trade", best.oid, oid, best.price, fill))
            best.qty -= fill
            qty -= fill
            if best.qty == 0:
                opposite.discard(best)
                del live[best.oid]
        return qty

    for event in events:
        kind = event[0]
        if kind == "limit" or kind == "ioc":
            _, oid, trader, side, price, qty = event
            seen_before = oid in used_ids
            used_ids.add(oid)
            if (
                seen_before
                or side not in ("B", "S")
                or not _is_int(price)
                or price <= 0
                or not _is_int(qty)
                or qty <= 0
            ):
                append(("reject", oid))
                continue
            used_ids.add(oid)
            left = match(oid, trader, side, price, qty)
            if left > 0:
                if kind == "limit":
                    order = _Order(oid, trader, side, price, left)
                    (bids if side == "B" else asks).add(order)
                    live[oid] = order
                    append(("rest", oid, left))
                else:
                    append(("expired", oid, left))
        elif kind == "market":
            _, oid, trader, side, qty = event
            seen_before = oid in used_ids
            used_ids.add(oid)
            if seen_before or side not in ("B", "S") or not _is_int(qty) or qty <= 0:
                append(("reject", oid))
                continue
            used_ids.add(oid)
            left = match(oid, trader, side, None, qty)
            if left > 0:
                append(("expired", oid, left))
        elif kind == "cancel":
            _, oid = event
            order = live.pop(oid, None) if _hashable(oid) else None
            if order is None:
                append(("reject", oid))
                continue
            (bids if order.side == "B" else asks).discard(order)
            append(("cancelled", oid, order.qty))
        elif kind == "amend":
            _, oid, new_qty = event
            order = live.get(oid) if _hashable(oid) else None
            if order is None or not _is_int(new_qty) or new_qty < 0:
                append(("reject", oid))
                continue
            book_side = bids if order.side == "B" else asks
            if new_qty == 0:
                del live[oid]
                book_side.discard(order)
                append(("cancelled", oid, order.qty))
                continue
            if new_qty > order.qty:
                # Loses time priority: re-queue a fresh entry at the back of its level.
                book_side.discard(order)
                fresh = _Order(oid, order.trader, order.side, order.price, new_qty)
                book_side.add(fresh)
                live[oid] = fresh
            else:
                order.qty = new_qty
            append(("amended", oid, new_qty))
        else:
            raise ValueError(f"unknown event kind: {kind!r}")
    return {"records": records, "bids": bids.snapshot(), "asks": asks.snapshot()}


def _hashable(value):
    try:
        hash(value)
    except TypeError:
        return False
    return True
