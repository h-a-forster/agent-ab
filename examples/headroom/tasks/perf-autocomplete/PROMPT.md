`typeahead.complete(entries, queries, k=5)` (in `typeahead/complete.py`) scores every merged
entry against every query. The nightly batch has 150,000 entries (about 60,000 distinct
phrases of one to four words, with case and spacing variants and weights between -20 and
400) and 30,000 queries (prefixes of phrases or of their later words, 1-12 characters, some
uppercased or with trailing spaces), with `k=8`, and it runs for hours.

Make that batch finish in under 15 seconds.

The output must stay identical to what the current implementation returns, for every input.
The rules in `README.md` all still hold, in particular:

- normalization with `str.lower` and whitespace collapsing, for phrases and queries alike
  (`str.lower` can change a string's length, and the length of the normalized phrase is a
  sort key);
- merging duplicates: weights summed, display text taken from the entry with the highest
  single weight (earliest on ties), whitespace-collapsed but not lowercased; merged entries
  with a total `<= 0` dropped;
- tier 0 (phrase starts with the query; an empty query matches everything) before tier 1
  (the query starts at a later word), each entry at most once, in its best tier;
- ordering by tier, total weight descending, normalized length ascending, normalized phrase;
- `ValueError` for a non-`int` weight or a `k` that is not a non-negative `int` (`bool`
  rejected in both);
- `entries` and `queries` may be any iterables; one result list per query, in query order.

Keep the signature and return format. Standard library only.
