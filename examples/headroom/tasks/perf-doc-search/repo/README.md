# minisearch

Batch full-text search over in-memory documents, used by the help-centre exporter.

```python
from minisearch import search

docs = [("d1", "The quick brown fox; the quick dog."),
        ("d2", "Quick-thinking foxes and a fox"),
        ("d3", "lazy dog, quick quick quick")]
search(docs, ["quick", "fox*", '"quick brown"', "quick -dog"])
# [["d3", "d1", "d2"], ["d2", "d1"], ["d1"], ["d2"]]
```

## Tokens

`tokenize(text)`: lowercase with `str.lower`, split on every character that is not an
ASCII letter or digit (`[^0-9a-z]`), and drop tokens shorter than two characters and the
stopwords listed in `STOPWORDS`.

## Queries

A query is read left to right as chunks: a quoted chunk `"..."` (optionally preceded by `-`,
as in `-"..."`), or a run of non-whitespace characters.

- In a bare chunk, a leading `-` makes it an exclusion and a trailing `*` makes it a prefix;
  what remains is the chunk's text. A quoted chunk's text is what is between the quotes; it
  is never a prefix.
- The chunk's text is tokenized with `tokenize`. No tokens: the chunk is ignored. Two or more
  tokens: a phrase clause (the `*` is then ignored). One token: a prefix clause if the chunk
  had the `*`, otherwise a term clause.
- Clauses without `-` are required, the others excluded. A query with no required clause
  returns `[]`.

## Matching and ranking

For a document's token list, a term clause counts the occurrences of the token, a prefix
clause the tokens that start with it, and a phrase clause the positions where its tokens
appear consecutively (overlapping occurrences all count).

A document matches when every required clause counts at least 1 and every excluded clause
counts 0. Its score is the sum of the required clauses' counts. Matches are ordered by score
(highest first), then number of tokens in the document (fewest first), then position of the
document in `docs` (earliest first). Each query returns the ids of the first `limit`
matches. Document ids are returned as given and need not be unique.

`search(docs, queries, limit=10)`: `docs` is an iterable of `(doc_id, text)`, `queries` an
iterable of strings; one result list per query, in order. `limit` must be a non-negative
`int` (not a `bool`), otherwise `ValueError`.

Run the tests with `python -m unittest discover -s tests -t .`.
