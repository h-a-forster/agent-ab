# kwtag

Tags known phrases (product names, places, jargon) in free text.

```python
from kwtag import tag

tag("Flights to New  York and newark", [("new york", "CITY"), ("Newark", "CITY"), ("new", "ADJ")])
# [(11, 20, "CITY"), (25, 31, "CITY")]
```

## Rules

- `keywords` is an iterable of `(phrase, label)`. A phrase is split into words with
  `str.split()` (so leading, trailing and repeated whitespace do not matter); a phrase with no
  words is ignored. Labels can be any object and are returned as given.
- A phrase matches at position `i` when its words appear there in order, each word compared
  character by character with ASCII-only case folding (`A`-`Z` equal `a`-`z`; no other
  character is folded, so `É` does not equal `é`), and consecutive words separated in the
  text by a run of one or more whitespace characters (`str.isspace`). The match ends right
  after its last word.
- Word characters are those where `ch.isalnum()` is true, plus `_`. A match may not start
  right after a word character, and may not end right before one (a phrase can still start
  or end with a non-word character such as `#` or `+`; the rule is about the text around the
  match).
- Scanning goes left to right. At each position where a match may start, the longest match
  (the largest end) among all phrases that satisfy the rules wins; if several phrases give
  the same end, the one that comes first in `keywords` wins. If the longest candidate is not
  allowed (for example it ends right before a word character), a shorter allowed one still
  counts. After a match, scanning continues at its end; otherwise at the next character.
- The result is a list of `(start, end, label)` with `text[start:end]` the matched text, in
  increasing `start` order. Matches never overlap.

Run the tests with `python -m unittest discover -s tests -t .`.
