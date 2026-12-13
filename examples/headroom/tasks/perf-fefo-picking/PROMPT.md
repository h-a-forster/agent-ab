`pickplan.allocate(lots, events)` (in `pickplan/allocate.py`) filters and sorts the whole
stock for every order. The warehouse replays a quarter at a time: 40,000 initial lots across
25 skus and 200,000 events (about 10% receipts, the rest orders of 1-160 units, 30% of them
`"all"` orders, a few hundred orders per day over about 400 days), and it takes hours.

Make that replay run in under 8 seconds.

The result must stay identical to what the current implementation returns, for every input.
All rules in `README.md` still hold, in particular:

- a lot is usable only while `expiry > day` and its remaining quantity is above 0;
- picking order: earliest expiry, then the smallest remaining quantity *at the time of the
  order* (a partly picked lot can move ahead of others with the same expiry), then `lot_id`
  in string order;
- `"all"` orders pick nothing (shortfall = `qty`) unless the usable lots cover the whole
  quantity; `"partial"` orders take what is there;
- an order for a sku that has no lots gets `(order_id, [], qty)`;
- validation of all lots and events (`ValueError`, `bool` never accepted, lot ids unique
  across initial and received lots, days never decreasing) before anything is allocated;
- `stock` lists every lot, including empty and expired ones, initial lots first, then
  received lots in event order; `lots` and `events` may be any iterables.

Keep the signature and return format. Standard library only.
