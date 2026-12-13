"""First-fit-decreasing container packing.

See README.md for the rules.
"""


def _is_int(value):
    return type(value) is int


def pack(items, capacity, max_bins=None):
    """Pack (item_id, size) items into containers of `capacity`.

    Returns {"bins": [[item_id, ...], ...], "free": [remaining, ...],
             "oversize": [item_id, ...], "unplaced": [item_id, ...]}.
    """
    if not _is_int(capacity) or capacity <= 0:
        raise ValueError("capacity must be a positive int")
    if max_bins is not None and (not _is_int(max_bins) or max_bins < 0):
        raise ValueError("max_bins must be None or a non-negative int")
    items = list(items)
    for item_id, size in items:
        if not _is_int(size) or size < 0:
            raise ValueError(f"bad size for item {item_id!r}: {size!r}")
    oversize = [item_id for item_id, size in items if size > capacity]
    # Largest first; sorted() is stable, so equal sizes keep their input order.
    order = sorted(range(len(items)), key=lambda i: -items[i][1])
    bins = []  # [remaining, [item_id, ...]]
    open_bins = []  # bins that still have room, in container order
    unplaced = []
    for i in order:
        item_id, size = items[i]
        if size > capacity:
            continue
        if size == 0 and bins:
            bins[0][1].append(item_id)  # every container has room for nothing
            continue
        for index, slot in enumerate(open_bins):
            if slot[0] >= size:
                slot[0] -= size
                slot[1].append(item_id)
                if slot[0] == 0:
                    del open_bins[index]
                break
        else:
            if max_bins is not None and len(bins) >= max_bins:
                unplaced.append(item_id)
            else:
                slot = [capacity - size, [item_id]]
                bins.append(slot)
                if slot[0] > 0:
                    open_bins.append(slot)
    return {
        "bins": [slot[1] for slot in bins],
        "free": [slot[0] for slot in bins],
        "oversize": oversize,
        "unplaced": unplaced,
    }
