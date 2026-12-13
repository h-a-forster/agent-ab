# trendline

Finds the longest rising run of sensor readings, allowing gaps, for the trend report.

```python
from trendline import longest_chain

longest_chain([5, 1, 3, 2, 4, None, 6, 5])
# [1, 3, 4, 6]   (readings 1, 2, 4, 6)
longest_chain([5, 1, 3, 2, 4, None, 6, 5], max_step=1)
# [2, 4, 7]      (readings 3, 4, 5)
longest_chain([5, 1, 3, 2, 4, None, 6, 5], min_gap=2)
# [2, 4, 6]      (readings 3, 4, 6)
```

## Rules

- `values` is an iterable of readings: `int` or `None` (a missing reading); anything else
  (including `bool` and `float`) raises `ValueError`. `max_step` is `None` or an `int >= 0`;
  `min_gap` an `int >= 1`; otherwise `ValueError`. All validation happens before any work.
- A chain is a list of indices `i1 < i2 < ... < ik` of non-missing readings where, for each
  consecutive pair `j, i`: `values[j] < values[i]` (strictly rising),
  `values[i] - values[j] <= max_step` (if `max_step` is not `None`), and `i - j >= min_gap`.
- For each index `i` (in order), the best chain ending at `i` extends the best chain ending
  at some allowed predecessor `j` with the greatest length; if several predecessors give the
  same length, the one with the largest index `j` is used. A reading with no allowed
  predecessor starts a chain of length 1.
- The result is the chain (list of indices, increasing) ending at the index whose best chain
  is longest; if several are equally long, the smallest such index. Empty input or only
  missing readings give `[]`.

Run the tests with `python -m unittest discover -s tests -t .`.
