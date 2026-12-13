"""Longest rising chain of readings.

See README.md for the rules.
"""

from bisect import bisect_left


def _is_int(value):
    return type(value) is int


def longest_chain(values, max_step=None, min_gap=1):
    """Return the indices of the longest rising chain in `values` (see README.md)."""
    if max_step is not None and (not _is_int(max_step) or max_step < 0):
        raise ValueError("max_step must be None or a non-negative int")
    if not _is_int(min_gap) or min_gap < 1:
        raise ValueError("min_gap must be an int >= 1")
    values = list(values)
    for value in values:
        if value is not None and not _is_int(value):
            raise ValueError(f"readings must be ints or None, got {value!r}")
    n = len(values)
    distinct = sorted({v for v in values if v is not None})
    if not distinct:
        return []
    rank = {v: r for r, v in enumerate(distinct)}
    size = 1
    while size < len(distinct):
        size *= 2
    # Max segment tree over value ranks; each node holds (length, index) or (0, -1).
    empty = (0, -1)
    tree = [empty] * (2 * size)
    length = [0] * n
    prev = [None] * n
    for i in range(n):
        # Readings at least `min_gap` positions back become available as predecessors.
        j = i - min_gap - 1 if min_gap > 1 else i - 1
        if j >= 0 and values[j] is not None:
            node = rank[values[j]] + size
            item = (length[j], j)
            if item > tree[node]:
                tree[node] = item
                node //= 2
                while node and item > tree[node]:
                    tree[node] = item
                    node //= 2
        v = values[i]
        if v is None:
            continue
        hi = rank[v]  # exclusive: strictly smaller values only
        lo = 0 if max_step is None else bisect_left(distinct, v - max_step)
        best = empty
        lo += size
        hi += size
        while lo < hi:
            if lo & 1:
                if tree[lo] > best:
                    best = tree[lo]
                lo += 1
            if hi & 1:
                hi -= 1
                if tree[hi] > best:
                    best = tree[hi]
            lo //= 2
            hi //= 2
        length[i] = best[0] + 1
        prev[i] = best[1] if best[1] >= 0 else None
    end = None
    for i in range(n):
        if length[i] and (end is None or length[i] > length[end]):
            end = i
    chain = []
    while end is not None:
        chain.append(end)
        end = prev[end]
    chain.reverse()
    return chain
