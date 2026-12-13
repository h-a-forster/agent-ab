`trendline.longest_chain(values, max_step=None, min_gap=1)` (in `trendline/chain.py`) is a
quadratic dynamic programme: every reading looks at every earlier reading. Our sensors now
produce 100,000 readings per report and it takes hours.

Make it handle 100,000 readings (ints drifting up and down over a range of a few hundred
thousand, about 3% missing, `max_step=40`, `min_gap=3`) in under 10 seconds.

The result must stay identical to what the current implementation returns, for every input.
All rules in `README.md` still hold, in particular:

- strictly rising values, the `max_step` bound (inclusive, only when not `None`) and the
  `min_gap` distance between consecutive chain indices (`i - j >= min_gap`);
- among predecessors giving the same best length, the largest index wins; among chain ends
  of the same maximal length, the smallest index wins;
- missing readings (`None`) are skipped but keep their positions (indices and `min_gap`
  count them);
- validation (`ValueError` for non-`int` readings, `bool` and `float` included, and for bad
  `max_step`/`min_gap`), done before any work;
- `values` may be any iterable; the empty result is `[]`.

Keep the signature and return format. Standard library only.
