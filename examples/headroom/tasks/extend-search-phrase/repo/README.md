# textidx

A small inverted-index text search library: documents with named text fields, a term index
with positions, tf-idf ranking, highlighting, explanations and prefix completion.

```python
from textidx import Index, explain, highlight

idx = Index({"title": 2.0, "body": 1.0})
idx.add("d1", {"title": "Quick brown fox", "body": "The fox jumps over the lazy dog."})
idx.add("d2", {"body": "A lazy afternoon."})
idx.search("lazy fox")          # [Hit(doc_id='d1', score=...)]
highlight(idx, "d1", "body", "lazy fox")
# 'The [fox] jumps over the [lazy] dog.'
explain(idx, "d1", "lazy fox")  # [('lazy', 1.0), ('fox', 5.079...)]
```

## Modules

* `textidx/tokenize.py` `tokenize`, `terms`, `Token`, `STOPWORDS`
* `textidx/index.py`    `Index`: `add`, `get`, `ids`, `terms`, `doc_freq`, `postings`, `positions`, `search`
* `textidx/query.py`    `parse`: query text to query terms
* `textidx/rank.py`     `idf`, `term_score`, `rank`, `search`, `Hit`
* `textidx/highlight.py` `highlight`
* `textidx/explain.py`  `explain`
* `textidx/complete.py` `complete`
* `textidx/corpus.py`   `load_jsonl`, `dump_jsonl`

## Invariants

1. **Tokens.** A token is a maximal run of ASCII letters and digits, lower-cased; any other
   character separates tokens. Each token of a field, stopwords included, takes the next
   position starting at 0, so positions keep gaps where stopwords were. Stopwords
   (`STOPWORDS`) are never indexed.
2. **Postings.** For every indexed term, `postings(term)` is `{doc_id: {field: [positions]}}`
   holding only fields where the term occurs, with increasing positions. A term occurs in the
   vocabulary (`terms()`) exactly when it has at least one posting; `doc_freq(term)` is the
   number of documents containing it in any field.
3. **Scoring.** `idf(t) = 1 + ln(N / df(t))`, with `N = len(index)`. A term's contribution to a
   document is the sum over fields of `occurrences * boost(field) * idf(t)`. A document's score
   is the sum of the contributions of the query terms.
4. **Matching.** The query is tokenized like a document; its distinct non-stopword terms are
   the query terms. A document matches when it contains every query term (in any field). A
   query without terms matches nothing.
5. **Ranking.** Results are `Hit(doc_id, score)` sorted by score descending, ties broken by doc
   id ascending (plain string order). `limit` (None or an int >= 0) keeps the first `limit`
   hits; anything else is a ValueError.
6. **Highlighting** wraps each token of a query term in `open`/`close` and leaves every other
   character of the field text unchanged.
7. **Explanations** list `(label, contribution)` for each query term that contributes to the
   document, in query order; the contributions sum to the document's score.
8. **Completion** lists vocabulary terms with a prefix by `doc_freq` descending, then
   alphabetically.
9. Documents always have every field of the index (`""` when left out); `get` returns a copy.

Run the tests with `python -m unittest discover -s tests -t .`.
