"""Prefix completion over the vocabulary."""


def complete(index, prefix, limit=10):
    """Terms of the index starting with `prefix` (lower-cased first), most frequent first
    (by doc_freq), ties in alphabetical order, at most `limit` of them."""
    prefix = prefix.lower()
    found = [term for term in index.terms() if term.startswith(prefix)]
    found.sort(key=lambda term: (-index.doc_freq(term), term))
    return found[:limit]
