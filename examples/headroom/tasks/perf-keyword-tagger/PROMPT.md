`kwtag.tag(text, keywords)` (in `kwtag/tagger.py`) tries every keyword phrase at every
possible start position, which is far too slow for our catalogue: tagging one document of
about 650,000 characters (100,000 words, mixed case, punctuation, newlines and tabs) against
3,000 phrases of one to three words takes many minutes.

Make that workload finish in under 10 seconds.

The result must stay identical to what the current implementation returns, for every input.
The rules are in `README.md`; all of them still hold, in particular:

- phrases are split with `str.split()`; empty phrases are ignored; labels are returned as
  given (any object);
- ASCII-only case folding (only `A`-`Z` fold; `É`/`é` and `ß`/`ss` do not match each other);
- the words of a phrase match across any run of one or more whitespace characters
  (`str.isspace`, so tabs, newlines and Unicode spaces count);
- whole-word matching: no match starts right after, or ends right before, a word character
  (`isalnum()` or `_`), whatever the phrase's own first and last characters are;
- leftmost-longest: at each start the longest allowed match wins, a shorter allowed match is
  used when the longest one is not allowed, and equal-length candidates go to the phrase that
  comes first in `keywords`; scanning resumes at the end of a match;
- `keywords` can be any iterable of `(phrase, label)` pairs.

Keep the signature and the `(start, end, label)` output format. Standard library only.
