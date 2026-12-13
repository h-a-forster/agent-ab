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
    for i in range(n):
        v = values[i]
        if v is None:
            continue
        best_len = 0
        best_j = None
        for j in range(0, i - min_gap + 1):
            u = values[j]
            if u is None or not u < v:
                continue
            if max_step is not None and v - u > max_step:
                continue
            # `>=` while j increases: among equally long chains, the latest predecessor wins.
            if length[j] >= best_len:
                best_len = length[j]
                best_j = j
        length[i] = best_len + 1
        prev[i] = best_j
    end = None
    for i in range(n):
        if length[i] and (end is None or length[i] > length[end]):
            end = i  # strict `>`: the earliest end wins ties
    chain = []
    while end is not None:
        chain.append(end)
        end = prev[end]
    chain.reverse()
    return chain
