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
    order = sorted(range(len(items)), key=lambda i: (-items[i][1], str(items[i][0])))
    limit = len(items) if max_bins is None else min(max_bins, len(items))
    # Max segment tree over container slots; unopened slots hold -1.
    size_pow = 1
    while size_pow < max(limit, 1):
        size_pow *= 2
    tree = [-1] * (2 * size_pow)
    contents = []
    free = []
    unplaced = []
    for i in order:
        item_id, size = items[i]
        if size > capacity:
            continue
        if tree[1] >= size:
            node = 1
            while node < size_pow:
                node *= 2
                if tree[node] < size:
                    node += 1
            slot = node - size_pow
            remaining = tree[node] - size
            contents[slot].append(item_id)
        elif len(contents) < limit:
            slot = len(contents)
            node = slot + size_pow
            remaining = capacity - size
            contents.append([item_id])
            free.append(0)
        else:
            unplaced.append(item_id)
            continue
        free[slot] = remaining
        tree[node] = remaining
        node //= 2
        while node:
            left = tree[2 * node]
            right = tree[2 * node + 1]
            tree[node] = left if left >= right else right
            node //= 2
    return {"bins": contents, "free": free, "oversize": oversize, "unplaced": unplaced}
