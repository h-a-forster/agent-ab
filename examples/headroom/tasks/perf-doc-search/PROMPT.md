`minisearch.search(docs, queries, limit=10)` (in `minisearch/engine.py`) re-tokenizes and
scans every document for every query. The help-centre export runs 3,000 queries against
20,000 documents (20-140 words each, a vocabulary of tens of thousands of words with a
Zipf-like distribution) and takes far too long.

Make that export (queries of one to three chunks mixing terms, `word*` prefixes, quoted
two-word phrases and `-word` exclusions, `limit=10`) finish in under 20 seconds, document
indexing included.

The output must stay identical to what the current implementation returns, for every input.
The query language and ranking are documented in `README.md`; all of it still holds, in
particular:

- tokenization (`tokenize` keeps its behaviour and stays public), including how a chunk's
  text is tokenized: a bare chunk that tokenizes to several tokens is a phrase, a chunk that
  tokenizes to nothing is ignored, stopwords and one-character tokens vanish, a quoted chunk
  is never a prefix;
- counting: term occurrences, tokens starting with a prefix, and phrase positions with
  overlapping occurrences all counted; a clause given twice counts twice;
- exclusions (`-term`, `-prefix*`, `-"a phrase"`) and the empty result when a query has no
  required clause;
- ordering by score (highest first), then document token count (fewest first), then the
  document's position in `docs`; document ids are returned as given, duplicates included;
- `limit` validation (`ValueError` for anything but a non-negative `int`, `bool` included);
- `docs` and `queries` may be any iterables.

Keep the signatures and return format. Standard library only.
