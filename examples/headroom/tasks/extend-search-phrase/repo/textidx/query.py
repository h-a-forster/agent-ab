"""Query parsing.

A query is plain text. It is tokenized like a document; its distinct non-stopword terms, in
order of first appearance, are the query terms, and a document matches when it contains every
one of them (in any field).
"""

from .tokenize import terms


def parse(query):
    """The distinct query terms of `query`, in order of first appearance."""
    if not isinstance(query, str):
        raise TypeError(f"query must be a str, not {type(query).__name__}")
    seen = []
    for term in terms(query):
        if term not in seen:
            seen.append(term)
    return seen
