"""Longest rising chain of readings.

See README.md for the rules.
"""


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
    length = [0] * n
    prev = [None] * n
    # Only non-missing readings are ever predecessors: keep them in parallel lists.
    seen_idx = []
    seen_val = []
    seen_len = []
    pending = 0  # readings at index < i - min_gap + 1 have been moved into seen_*
    for i in range(n):
        while pending <= i - min_gap:
            if values[pending] is not None:
                seen_idx.append(pending)
                seen_val.append(values[pending])
                seen_len.append(length[pending])
            pending += 1
        v = values[i]
        if v is None:
            continue
        low = None if max_step is None else v - max_step
        best_len = 0
        best_j = None
        for j, u, lj in zip(seen_idx, seen_val, seen_len):
            if u < v and (low is None or u >= low) and lj >= best_len:
                best_len = lj
                best_j = j
        length[i] = best_len + 1
        prev[i] = best_j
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
