# pickplan

Allocates warehouse picks to orders, first expired first out, and tracks what is left.

```python
from pickplan import allocate

lots = [("L1", "milk", 5, 10), ("L2", "milk", 3, 8), ("L3", "milk", 4, 8)]
events = [
    ("order", "o1", 1, "milk", 4, "partial"),
    ("receive", "L4", 2, "milk", 2, 7),
    ("order", "o2", 7, "milk", 9, "all"),
    ("order", "o3", 7, "milk", 9, "partial"),
]
allocate(lots, events)
# picks: [("o1", [("L2", 3), ("L3", 1)], 0),
#         ("o2", [], 9),
#         ("o3", [("L3", 3), ("L1", 5)], 1)]
# stock: [("L1", 0), ("L2", 0), ("L3", 0), ("L4", 2)]
```

## Rules

- A lot is `(lot_id, sku, qty, expiry)`: `lot_id` a `str`, unique across initial and
  received lots; `qty` an `int >= 0`; `expiry` an `int` day.
- `events` is processed in order. `("receive", lot_id, day, sku, qty, expiry)` adds a lot.
  `("order", order_id, day, sku, qty, mode)` asks for `qty` (an `int >= 1`) units of `sku`;
  `mode` is `"all"` or `"partial"`. Event days are `int`s and must not decrease. Every
  violation (any other event kind, `bool` values included) raises `ValueError` before
  anything is allocated.
- For an order on day `d`, a lot is usable when it has the order's sku, a remaining
  quantity above 0, and `expiry > d` (a lot is no longer usable on its expiry day).
- Usable lots are picked in order of earliest expiry, then smallest remaining quantity
  (at the time of the order), then `lot_id` (string order). Each lot gives
  `min(still needed, its remaining)`, until the order is complete or the usable lots run
  out.
- `"partial"` orders take what they can; the shortfall is what is still needed.
  `"all"` orders are filled only if the usable lots hold at least `qty` in total; otherwise
  nothing is picked and the shortfall is `qty`.
- Returns `(picks, stock)`: `picks` has one `(order_id, [(lot_id, qty), ...], shortfall)`
  per order event, in event order, the pick list in picking order; `stock` has
  `(lot_id, remaining)` for every lot (expired and empty ones included), initial lots first
  in their given order, then received lots in event order.

Run the tests with `python -m unittest discover -s tests -t .`.
