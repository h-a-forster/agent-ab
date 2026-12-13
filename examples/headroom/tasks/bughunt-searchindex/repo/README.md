# minisearch

A small in-memory full-text search index with BM25 ranking, phrase and prefix queries,
exclusions, autocomplete, and document removal/update.

```python
from minisearch import Index

idx = Index()
idx.add("d1", "The Tower of London")
idx.add("d2", "London bridge is falling down")
idx.search("london")            # [('d1', 0.18...), ('d2', 0.15...)]
idx.search('"tower of london"') # [('d1', ...)]
idx.search("lond*")             # prefix query
```

Run the tests with `python -m unittest discover -s tests -t .`.

## Text analysis (`minisearch.analysis`)

* `normalize(text)`: Unicode NFKD, then drop combining marks, then `str.casefold()`. So
  `"Café"` becomes `"cafe"` and `"Straße"` becomes `"strasse"`.
* `tokenize(text)`: normalizes, then splits into tokens, the maximal runs of letters and digits
  (regex `[^\W_]+`). Returns a list of `(term, position)` pairs for the **non-stop-word** tokens.
  Positions number **all** tokens of the text from 0, stop words included, so removing stop
  words leaves gaps: `tokenize("The Tower of London")` is `[("tower", 1), ("london", 3)]`.
* `STOP_WORDS`: `a an and are as at be by for from in is it of on or the to with`.

## Index

`Index(k1=1.2, b=0.75)`.

* `add(doc_id, text)`: `doc_id` is a string; `ValueError` if it is already present.
* `remove(doc_id)`, `update(doc_id, text)`: `KeyError` if `doc_id` is not present. `update`
  replaces the document's text.
* After any sequence of `add`, `remove` and `update`, every query result, score, statistic and
  vocabulary listing is exactly what a fresh index holding the current documents would give.
* `len(idx)`, `doc_id in idx`.
* `doc_length(doc_id)`: number of non-stop-word tokens. `avg_doc_length`: mean of the
  document lengths (0.0 when empty). `doc_freq(word)`: number of documents containing the
  normalized `word` (0 if none).
* `positions(word, doc_id)`: sorted positions (as defined by `tokenize`) of the normalized
  `word` in the document; `[]` if absent.
* The vocabulary is the set of terms that occur in at least one current document.
  `terms_with_prefix(prefix)`: vocabulary terms starting with `normalize(prefix)`, sorted.
  `suggest(prefix, limit=5)`: the same terms ordered by `doc_freq` descending, ties
  alphabetically, at most `limit`.

## Queries

`search(query, limit=None)` returns a list of `(doc_id, score)`, highest score first, **ties
broken by `doc_id` ascending** (plain string comparison), at most `limit` entries (all when
`None`). `search_ids(query, limit=None)` returns just the ids in the same order;
`count(query)` the number of matching documents.

Query syntax (whitespace separates query words):

* `"several words"`: a phrase. Its text is tokenized like a document; it matches a document
  that contains those terms at the same relative positions (gaps from stop words included:
  `"tower of london"` needs `london` two positions after `tower`, and `"tower london"` needs it
  one position after). An unterminated quote runs to the end of the query.
* `word*`: a prefix. The text before `*` is normalized exactly like document text
  (`normalize`) and split into tokens the same way; its first token is the prefix, and the clause matches documents containing any vocabulary term that starts
  with it. An empty prefix is ignored.
* `word`: tokenized like a document; one token is a term clause, several tokens
  (`e-mail`) form a phrase clause.
* `-word` (also `-"phrase"`): exclusion; documents matching that term or phrase are removed
  from the result.
* Clauses whose text yields no non-stop-word token are ignored. A document matches when it
  matches every non-excluded clause and no excluded one. A query with no non-excluded
  clause returns no results.

Scoring is BM25. For each distinct term contributed by the non-excluded clauses (a term
clause's term, every term of a phrase, every vocabulary term a prefix expands to) that occurs
in the document:

```
idf(t)   = ln(1 + (N - df + 0.5) / (df + 0.5))
score   += idf(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len / avg_len))
```

where `N` is the number of documents, `df = doc_freq(t)`, `tf` the number of occurrences of `t`
in the document, `len` its `doc_length` and `avg_len` the `avg_doc_length`.
