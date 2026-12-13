`matchbook.run(events)` (in `matchbook/engine.py`) replays a day of order events, and it has
become far too slow: it re-scans and re-sorts the whole book for every fill and scans it for
every cancel and amend. A full day takes hours.

Make `run` fast enough that 200,000 events (about 55% limit orders, 8% IOC, 3% market, 22%
cancels and 11% amends, around 200 traders, prices within a few hundred ticks, tens of
thousands of orders resting at once) finish in under 10 seconds.

The output must stay identical to what the current implementation returns, for every input:
the same `records` list (same tuples, same order), the same `bids`/`asks` level lists, and the
same `ValueError` for an unknown event kind. The rules are documented in `README.md`; pay
particular attention to:

- price-time priority, with one shared priority-time counter for orders that rest and for
  amends that increase quantity (those go to the back of the queue at their price; reducing or
  keeping the quantity keeps the place);
- self-trade prevention removing the resting order and continuing to match;
- the validation rules (`bool` is not a valid price or quantity; a rejected order does not use
  up its id; an id used by an accepted order can never be used again);
- `cancel`/`amend` of an order that is not resting being a `reject`;
- `run` accepting any iterable of events, including a generator.

Keep the public API (`matchbook.run`) unchanged. Standard library only.
