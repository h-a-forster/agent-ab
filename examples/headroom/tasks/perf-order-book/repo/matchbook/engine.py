"""Price-time priority matching engine for a single instrument.

See README.md for the event and record formats and the matching rules.
"""


def _is_int(value):
    return type(value) is int


def _crosses(side, limit, resting_price):
    """Can an incoming order on `side` with `limit` (None = market) trade at `resting_price`?"""
    if limit is None:
        return True
    if side == "B":
        return resting_price <= limit
    return resting_price >= limit


def _priority(order):
    price_key = -order["price"] if order["side"] == "B" else order["price"]
    return (price_key, order["seq"])


def _match(book, records, oid, trader, side, limit, qty):
    """Match an incoming order against the book; return the quantity left over."""
    while qty > 0:
        candidates = [
            o for o in book if o["side"] != side and _crosses(side, limit, o["price"])
        ]
        if not candidates:
            break
        candidates.sort(key=_priority)
        best = candidates[0]
        if best["trader"] == trader:
            # Self-trade prevention: the resting order is cancelled, matching goes on.
            book.remove(best)
            records.append(("stp", best["oid"], best["qty"]))
            continue
        fill = min(qty, best["qty"])
        if side == "B":
            records.append(("trade", oid, best["oid"], best["price"], fill))
        else:
            records.append(("trade", best["oid"], oid, best["price"], fill))
        best["qty"] -= fill
        qty -= fill
        if best["qty"] == 0:
            book.remove(best)
    return qty


def _find(book, oid):
    for order in book:
        if order["oid"] == oid:
            return order
    return None


def _levels(book, side):
    totals = {}
    for order in book:
        if order["side"] != side:
            continue
        qty, count = totals.get(order["price"], (0, 0))
        totals[order["price"]] = (qty + order["qty"], count + 1)
    prices = sorted(totals, reverse=(side == "B"))
    return [(price, totals[price][0], totals[price][1]) for price in prices]


def run(events):
    """Process `events` in order and return the records and the final book.

    Returns a dict with keys "records" (list of tuples), "bids" and "asks"
    (lists of (price, total_qty, order_count) tuples, best price first).
    """
    book = []
    used_ids = set()
    records = []
    seq = 0
    for event in events:
        kind = event[0]
        if kind in ("limit", "ioc"):
            _, oid, trader, side, price, qty = event
            if (
                oid in used_ids
                or side not in ("B", "S")
                or not _is_int(price)
                or price <= 0
                or not _is_int(qty)
                or qty <= 0
            ):
                records.append(("reject", oid))
                continue
            used_ids.add(oid)
            left = _match(book, records, oid, trader, side, price, qty)
            if left > 0:
                if kind == "limit":
                    seq += 1
                    book.append(
                        {"oid": oid, "trader": trader, "side": side, "price": price,
                         "qty": left, "seq": seq}
                    )
                    records.append(("rest", oid, left))
                else:
                    records.append(("expired", oid, left))
        elif kind == "market":
            _, oid, trader, side, qty = event
            if oid in used_ids or side not in ("B", "S") or not _is_int(qty) or qty <= 0:
                records.append(("reject", oid))
                continue
            used_ids.add(oid)
            left = _match(book, records, oid, trader, side, None, qty)
            if left > 0:
                records.append(("expired", oid, left))
        elif kind == "cancel":
            _, oid = event
            order = _find(book, oid)
            if order is None:
                records.append(("reject", oid))
                continue
            book.remove(order)
            records.append(("cancelled", oid, order["qty"]))
        elif kind == "amend":
            _, oid, new_qty = event
            order = _find(book, oid)
            if order is None or not _is_int(new_qty) or new_qty < 0:
                records.append(("reject", oid))
                continue
            if new_qty == 0:
                book.remove(order)
                records.append(("cancelled", oid, order["qty"]))
                continue
            if new_qty > order["qty"]:
                # Increasing the quantity loses time priority.
                seq += 1
                order["seq"] = seq
            order["qty"] = new_qty
            records.append(("amended", oid, new_qty))
        else:
            raise ValueError(f"unknown event kind: {kind!r}")
    return {"records": records, "bids": _levels(book, "B"), "asks": _levels(book, "S")}
