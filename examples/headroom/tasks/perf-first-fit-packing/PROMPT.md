`loadplan.pack(items, capacity, max_bins=None)` (in `loadplan/packing.py`) is first-fit
decreasing, but it finds each item's container by scanning all open containers, so it is
quadratic in the number of containers. A day's manifest has 200,000 parcels (sizes from 0
up to a bit above the capacity of 1000, most between 1 and 700, giving around 75,000
containers) and it runs for hours.

Make that manifest (with `max_bins=None`) pack in under 15 seconds; runs with a `max_bins`
limit must of course stay correct too.

The output must stay identical to what the current implementation returns, for every input.
All rules in `README.md` still hold, in particular:

- validation of every argument and every size before anything is packed (`ValueError`;
  `bool` is not an `int` here);
- `oversize` lists the too-large items in input order;
- largest first, equal sizes in input order (not by id);
- the lowest-numbered container with enough room wins; a size-0 item goes into container 0
  whenever one exists, even a full one;
- when `max_bins` containers are open and none fits, the item goes to `unplaced` (in packing
  order) and later items may still fit into the open containers; `max_bins=0` is allowed;
- `items` may be any iterable; the result dict has the same keys, lists and order.

Keep the signature and return format. Standard library only.
