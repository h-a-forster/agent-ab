# rollstat

Rolling statistics for the latency dashboard.

```python
from rollstat import rolling_percentiles

samples = [(0, 30), (1, 10), (1, None), (5, 20), (11, 50)]
rolling_percentiles(samples, window=10, q=50)
# [30, 10, 10, 20, 20]
```

## Rules

- `samples` is an iterable of `(t, value)`. `t` is an `int`, and timestamps must not
  decrease. `value` is an `int`, a `float` or `None`. `None` and NaN are missing values. Any
  violation (including a `bool` timestamp or value) raises `ValueError` before any result is
  computed.
- `window` must be an `int > 0`, `q` an `int` from 0 to 100, `min_count` an `int >= 1`
  (`bool` is never accepted), otherwise `ValueError`.
- The window of sample `i` holds the non-missing values of samples `j <= i` (in input
  order, so later samples with the same timestamp are not included) with
  `t_i - window < t_j <= t_i`: the start is exclusive, the end inclusive.
- If the window holds fewer than `min_count` values, the result for `i` is `None`
  (a sample with a missing value still gets a result).
- Otherwise the result is the nearest-rank percentile: with the window's `n` values sorted
  ascending, the value at 1-based rank `max(1, ceil(q * n / 100))`, computed exactly in
  integers (so `q = 0` gives the minimum and `q = 100` the maximum).
- The result is a list with one entry per sample, in input order.

Run the tests with `python -m unittest discover -s tests -t .`.
