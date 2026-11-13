"""Rolling nearest-rank percentiles over a time window.

See README.md for the rules.
"""

from bisect import bisect_left, insort
from collections import deque


def _is_int(value):
    return type(value) is int


def _is_missing(value):
    return value is None or value != value  # None or NaN


def rolling_percentiles(samples, window, q, min_count=1):
    """For each sample, the q-th percentile of the values in its trailing time window."""
    if not _is_int(window) or window <= 0:
        raise ValueError("window must be a positive int")
    if not _is_int(q) or not 0 <= q <= 100:
        raise ValueError("q must be an int between 0 and 100")
    if not _is_int(min_count) or min_count < 1:
        raise ValueError("min_count must be an int >= 1")
    samples = list(samples)
    for index, (t, value) in enumerate(samples):
        if not _is_int(t):
            raise ValueError(f"timestamp {index} is not an int")
        if index and t < samples[index - 1][0]:
            raise ValueError(f"timestamp {index} goes backwards")
        if value is not None and type(value) not in (int, float):
            raise ValueError(f"value {index} is not a number")
    out = []
    ordered = []      # sorted non-missing values currently in the window
    live = deque()    # (t, value) of those values, in input order
    added = 0         # samples[:added] have been added
    for t, value in samples:
        # Add every sample up to and including the current timestamp.
        while added < len(samples) and samples[added][0] <= t:
            at, av = samples[added]
            if not _is_missing(av):
                insort(ordered, av)
                live.append((at, av))
            added += 1
        start = t - window
        while live and live[0][0] <= start:
            _, old = live.popleft()
            del ordered[bisect_left(ordered, old)]
        n = len(ordered)
        if n < min_count:
            out.append(None)
            continue
        rank = max(1, -(-q * n // 100))
        out.append(ordered[rank - 1])
    return out
