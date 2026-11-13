# matchbook

A price-time priority matching engine for one instrument. `matchbook.run(events)` replays a
list of events and returns what happened plus the final book.

```python
from matchbook import run

out = run([
    ("limit", "a1", "alice", "S", 101, 5),
    ("limit", "b1", "bob", "B", 102, 3),
])
out["records"]  # [("rest", "a1", 5), ("trade", "b1", "a1", 101, 3)]
out["asks"]     # [(101, 2, 1)]
```

## Events

| Event | Meaning |
|---|---|
| `("limit", oid, trader, side, price, qty)` | Limit order; any remainder rests on the book. |
| `("ioc", oid, trader, side, price, qty)` | Immediate-or-cancel: like `limit`, but a remainder expires. |
| `("market", oid, trader, side, qty)` | Matches at any price; a remainder expires. |
| `("cancel", oid)` | Removes a resting order. |
| `("amend", oid, new_qty)` | Sets the remaining quantity of a resting order. |

`side` is `"B"` (buy) or `"S"` (sell). Prices and quantities are `int` (a `bool` is not an
`int` here). Any other event kind raises `ValueError`.

## Rules

1. A new order (`limit`, `ioc`, `market`) is rejected (`("reject", oid)`, nothing else happens)
   if its id was already used by an accepted order (live or not), its side is not `"B"`/`"S"`,
   or its price (not for `market`) or quantity is not a positive `int`. A rejected order does
   not use up its id.
2. Matching: an incoming buy trades with resting sells whose price is `<=` its limit (any price
   for `market`), an incoming sell with resting buys whose price is `>=` its limit. Best price
   first (lowest ask, highest bid); at the same price, the earliest priority time first.
3. Each fill appends `("trade", buy_oid, sell_oid, price, qty)`; the price is the resting
   order's price and qty is the smaller of the two remaining quantities.
4. Self-trade prevention: when the next resting order to match belongs to the same trader as
   the incoming order, that resting order is removed from the book, `("stp", resting_oid,
   resting_remaining_qty)` is appended, and matching continues with the next order.
5. After matching, a `limit` remainder rests on the book (`("rest", oid, qty)`) with a new
   priority time; an `ioc` or `market` remainder is dropped (`("expired", oid, qty)`). A fully
   filled order adds neither.
6. `cancel` of a resting order appends `("cancelled", oid, remaining_qty)`; of anything else
   (unknown, filled, cancelled, expired, rejected) appends `("reject", oid)`.
7. `amend` of a resting order with an `int` `new_qty >= 0`: 0 cancels it exactly like
   `cancel`; otherwise the remaining quantity becomes `new_qty` and `("amended", oid,
   new_qty)` is appended. Increasing the quantity gives the order a new priority time (back
   of the queue at its price); keeping or reducing it keeps its priority. Amend never trades.
   Anything else appends `("reject", oid)`.
8. Priority times come from one counter shared by resting and amended orders.

`run` returns `{"records": [...], "bids": [...], "asks": [...]}`; bids and asks are lists of
`(price, total_qty, order_count)` per price level, best price first.

Run the tests with `python -m unittest discover -s tests -t .`.
