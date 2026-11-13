"""Rolling nearest-rank percentiles over a time window.

See README.md for the rules.
"""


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
    for i, (t, _) in enumerate(samples):
        current = [
            samples[j][1]
            for j in range(i + 1)
            if t - window < samples[j][0] <= t and not _is_missing(samples[j][1])
        ]
        if len(current) < min_count:
            out.append(None)
            continue
        current.sort()
        rank = max(1, -(-q * len(current) // 100))  # ceil(q * n / 100), at least 1
        out.append(current[rank - 1])
    return out
