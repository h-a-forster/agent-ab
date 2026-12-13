# loadplan

Plans how parcels are loaded into containers, using first-fit decreasing.

```python
from loadplan import pack

pack([("a", 4), ("b", 7), ("c", 3), ("d", 12), ("e", 3)], capacity=10)
# {"bins": [["b", "c"], ["a", "e"]], "free": [0, 3], "oversize": ["d"], "unplaced": []}
```

## Rules

- `items` is an iterable of `(item_id, size)`; every size must be an `int >= 0` (not a
  `bool`), otherwise `ValueError` (checked for all items before anything is packed).
  `capacity` must be an `int > 0`; `max_bins` is `None` (no limit) or an `int >= 0`;
  otherwise `ValueError`.
- Items larger than `capacity` are not packed; their ids are listed in `oversize`, in input
  order.
- The other items are packed largest first; items of equal size keep their input order.
- Each item goes into the lowest-numbered container whose remaining capacity is at least its
  size (so a size-0 item goes into container 0 whenever one exists). If no container fits, a
  new container is opened at the end, unless `max_bins` containers are already open: then
  the item is listed in `unplaced` (in packing order) and packing continues with the next
  item, which may still fit into an open container.
- The result: `bins` lists each container's item ids in the order they were added, `free`
  each container's remaining capacity.

Run the tests with `python -m unittest discover -s tests -t .`.
