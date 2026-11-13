Extend `textidx`, the search library in this repository, with a real query language and with
document updates. Read `README.md` first: its invariants stay true except where this text
changes them. The work touches `query.py`, `rank.py`, `highlight.py`, `explain.py`,
`index.py` and `__init__.py`.

Everything below applies to the query string given to `Index.search`, `textidx.search`,
`highlight` and `explain`; all four must use the new language. The shape of the parsed query
(what `parse` returns) is up to you; only those four functions are checked. A new exception
`textidx.QueryError` (a subclass of `ValueError`) is raised by all four for an invalid query; a
non-string query is still a `TypeError`.

## Syntax

1. **Lexing**, left to right. Whitespace (`str.isspace`) separates tokens. `(` and `)` are
   tokens on their own. `"` starts a phrase that runs to the next `"` (no escapes); a phrase
   without its closing quote is a `QueryError`. Anything else is a word: a maximal run of
   characters other than whitespace, `(`, `)` and `"`. A word that is exactly `AND`, `OR` or
   `NOT` (upper case) is an operator; any other spelling (`and`, `Not`) is an ordinary word.
2. **Field scope.** A word `name:rest`, where `name` (the text before the first `:`) is a field
   of the index, is scoped to that field. If `rest` is non-empty, `rest` is the scoped word. If
   `rest` is empty, a phrase must start right after the colon (`title:"quick fox"`) and that
   phrase is scoped; otherwise it is a `QueryError`. If `name` is not a field of the index the
   whole word is an ordinary word (so `foo:bar` is tokenized to `foo` and `bar`).
3. **Words** are tokenized like document text. Each non-stopword term becomes a term operand
   (scoped if the word is). A word with several terms (`e-mail`, `title:x-ray`) is the AND of
   its term operands. A word with no terms is empty (rule 7).
4. **Precedence.** `NOT` (a prefix operator) binds tightest, then `AND`, then `OR`. Two operands
   written next to each other with no operator between them are joined by `AND`, with the same
   precedence as an explicit `AND`. Parentheses group. So `a OR b c` means `a OR (b AND c)`,
   `NOT a b` means `(NOT a) AND b`, and `NOT NOT a` matches what `a` matches.
5. **Syntax errors** raise `QueryError`: an operator missing an operand (`AND a`, `a OR`, `NOT`,
   `a AND OR b`, `(NOT)`), unbalanced parentheses (`(a`, `a)`), empty parentheses `()`, an
   unterminated phrase, and a bad field scope (rule 2). Syntax is checked before rule 7, so
   `the AND` is an error although `the` is empty.
6. **Phrases.** The phrase text is tokenized like a field. Leading and trailing stopwords are
   dropped. The remaining tokens keep their positions relative to the first one, so a
   stopword inside a phrase stands for exactly one position, which may hold any token in the
   document. A phrase occurs at position `p` of a field of a document when its first term is
   at `p` and every later term is at `p` plus its offset, all in that same field. Every start
   position counts as an occurrence, overlapping ones included (`"go go"` occurs twice in
   `go go go`). A phrase left with one term is exactly that term operand. A phrase left with
   no term (`""`, `"the of"`) is empty.
7. A query with no tokens at all (empty or only whitespace) is empty, not a syntax error.
   **Empty operands** are dropped from the `AND` or `OR` they are in; `NOT` of an empty operand
   and parentheses around one are empty too. A query that is empty as a whole matches nothing
   (`search` returns `[]`, `highlight` returns the text unchanged, `explain` returns `[]`).

## Matching, scoring, ranking

8. A term operand matches a document that contains the term in any field (a scoped one: in that
   field); a phrase matches when it occurs at least once (in any field, or in its scope field).
   `AND` is intersection, `OR` union, and `NOT x` is every document in the index that `x` does
   not match. `NOT` may stand anywhere an operand can, also first or alone (`NOT fox`).
9. **Leaves.** Every term or phrase operand is a leaf. A leaf is identified by its scope (a field
   or none) and its terms with their offsets, so `fox`, `"fox"` and `"the fox"` are the same
   leaf, while `fox` and `title:fox` are different leaves. A leaf is positive when it is not
   inside any `NOT` (at any depth: the leaves of `NOT NOT a` are not positive).
10. A leaf's contribution to a document is (the sum over the fields in its scope, all fields if
    unscoped, of its occurrences in that field times the field's boost) times (the sum of the
    idf of its terms, a repeated term counted each time). For a single term this is exactly the
    existing per-term contribution of README invariant 3.
11. The score of a matching document is the sum of the contributions of the **distinct**
    positive leaves of the query (each counted once however often it is written), including
    leaves of `OR` branches that did not decide the match. Leaves inside a `NOT` never
    contribute. A document can match with score 0.0 (`NOT fox`).
12. Ranking stays as before: score descending, ties by doc id ascending, `limit` as before.
    A query that uses none of the new syntax (no quotes, parentheses, upper-case operator
    words or `field:` prefixes) matches and scores exactly as it did.

## highlight and explain

13. `highlight(index, doc_id, field, query, open="[", close="]")` marks every occurrence, in
    that field, of every positive leaf whose scope is none or that field, whether or not the
    document matches the query as a whole. An occurrence covers the tokens from its first term
    to its last term, and the wrapped text runs from the start of the first of those tokens to
    the end of the last (inner stopwords, spaces and punctuation included). Occurrences that
    share at least one token are merged into one wrapped span; occurrences that share no token
    stay separate even when next to each other (`[quick] [fox]`).
14. `explain(index, doc_id, query)` returns one `(label, contribution)` per distinct positive
    leaf with a non-zero contribution to that document, in order of the leaf's first
    appearance in the query text. The label of a single-term leaf is the term (`fox`); a
    phrase leaf is `"` + its terms joined by single spaces, with one `_` for each position a
    stopword held, + `"` (`"state _ _ art"` for `"state of the art"`); a scoped leaf is
    prefixed with `field:` (`title:fox`, `title:"brown fox"`). The contributions add up to the
    document's score for the query.

## Updates

15. `Index.remove(doc_id)` removes a document (`KeyError` if it is not in the index).
    Afterwards everything behaves as if the document had never been added: `len`, `ids`,
    `get`, `postings`, `positions`, `doc_freq`, `terms` (a term left without postings
    disappears from it), idf and scores, `NOT` results, `complete` and `dump_jsonl`.
16. `Index.update(doc_id, fields)` replaces a document completely (fields it leaves out become
    `""`). It raises `KeyError` if the document is not in the index, and validates the new
    fields like `add` before changing anything (on `ValueError` the old document stays).
    Afterwards everything behaves as if the document had been added with the new fields only.
