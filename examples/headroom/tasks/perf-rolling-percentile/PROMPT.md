`rollstat.rolling_percentiles(samples, window, q, min_count=1)` (in
`rollstat/percentile.py`) rebuilds and sorts the window from scratch for every sample, and it
also scans all earlier samples each time. The dashboard's daily job has 200,000 samples with
a window holding around 100,000 of them, and it runs for hours.

Make it handle 200,000 samples (timestamps rising by 0-2 per sample, int latencies mostly
between 1 and 2,000 with occasional large outliers, about 2% missing, `window=100_000`,
`q=95`, `min_count=50`) in under 30 seconds.

The output must stay identical to what the current implementation returns, for every input.
All rules in `README.md` still hold, in particular:

- the window of sample `i` is `t_i - window < t_j <= t_i` over samples `j <= i` only (later
  samples with the same timestamp are not in it);
- `None` and NaN are missing: skipped in the window, but the sample still gets a result;
- `None` when fewer than `min_count` values are in the window;
- nearest rank `max(1, ceil(q * n / 100))` computed exactly in integers;
- values may be ints or floats (mixed);
- validation (`ValueError`, `bool` never accepted) of every argument and every sample before
  any result is computed, including timestamps that go backwards;
- `samples` may be any iterable.

Keep the signature and return format. Standard library only.
