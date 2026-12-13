"""Marking query matches in a document's text."""

from .query import parse
from .tokenize import tokenize


def highlight(index, doc_id, field, query, open="[", close="]"):
    """The text of `field` in document `doc_id` with every token of a query term wrapped in
    `open`...`close`. Everything else, including whitespace and punctuation, is unchanged.

    KeyError if the document is not in the index; ValueError if the field is unknown.
    """
    if field not in index.fields:
        raise ValueError(f"unknown field {field!r}")
    text = index.get(doc_id)[field]
    wanted = set(parse(query))
    out, last = [], 0
    for tok in tokenize(text):
        if tok.term in wanted:
            out.append(text[last:tok.start])
            out.append(open + text[tok.start:tok.end] + close)
            last = tok.end
    out.append(text[last:])
    return "".join(out)
