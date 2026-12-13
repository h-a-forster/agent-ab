"""First-expired-first-out pick allocation.

See README.md for the rules.
"""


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


def allocate(lots, events):
    """Allocate picks for orders from lots, first expired first out.

    Returns (picks, stock): picks has one (order_id, [(lot_id, qty), ...], shortfall) per
    order event; stock lists (lot_id, remaining) for every lot, initial lots first, then
    received lots in the order they arrived.
    """
    lots = [list(lot) for lot in lots]
    events = list(events)
    _validate(lots, events)
    by_sku = {}
    for lot in lots:
        by_sku.setdefault(lot[1], []).append(lot)
    picks = []
    for event in events:
        if event[0] == "receive":
            _, lot_id, _, sku, qty, expiry = event
            lot = [lot_id, sku, qty, expiry]
            lots.append(lot)
            by_sku.setdefault(sku, []).append(lot)
            continue
        _, order_id, day, sku, qty, mode = event
        candidates = by_sku.get(sku, [])
        # Forget lots that are empty or expired for good (days never decrease).
        candidates[:] = [lot for lot in candidates if lot[2] > 0 and lot[3] > day]
        usable = list(candidates)
        usable.sort(key=lambda lot: (lot[3], lot[2], lot[0]))
        if mode == "all" and sum(lot[2] for lot in usable) < qty:
            picks.append((order_id, [], qty))
            continue
        need = qty
        taken = []
        for lot in usable:
            if need == 0:
                break
            n = min(need, lot[2])
            lot[2] -= n
            need -= n
            taken.append((lot[0], n))
        picks.append((order_id, taken, need))
    return picks, [(lot[0], lot[2]) for lot in lots]
