# typeahead

Ranked completions for the search box, computed in batches from the phrase log.

```python
from typeahead import complete

entries = [("New York", 50), ("new  york", 20), ("Newark", 30), ("York Minster", 40)]
complete(entries, ["new", "yo", "york m"], k=2)
# [["New York", "Newark"], ["York Minster", "New York"], ["York Minster"]]
```

## Rules

- `entries` is an iterable of `(phrase, weight)`; `weight` must be an `int` (not a `bool`),
  otherwise `ValueError`. `k` must be a non-negative `int` (not a `bool`), otherwise
  `ValueError`.
- A phrase is normalized by lowercasing it (`str.lower`) and collapsing whitespace: words
  from `str.split()` joined by single spaces. Phrases that normalize to `""` are ignored.
- Entries with the same normalized phrase are merged: their weights are summed. The merged
  entry is displayed as the whitespace-collapsed (but not lowercased) phrase of the entry with
  the highest single weight; on equal weights, the earliest such entry. Merged entries whose
  total weight is not positive (`<= 0`) are dropped.
- Queries are normalized the same way (so `"  NEW  "` is `"new"`, and an empty or blank query
  is `""`).
- A merged entry matches a query `q` in tier 0 when its normalized phrase starts with `q`
  (every entry matches `""`), otherwise in tier 1 when `" " + q` occurs in its normalized
  phrase (the query starts at a later word). Other entries do not match.
- Matches are ordered by tier, then total weight (highest first), then length of the
  normalized phrase (shortest first), then the normalized phrase (string order). The result
  for a query is the display strings of the first `k`.
- `complete` returns one list per query, in query order. `queries` may be any iterable.

Run the tests with `python -m unittest discover -s tests -t .`.
