"""Marking query matches in a document's text."""

from .query import parse, positive_leaves
from .rank import occurrence_starts
from .tokenize import tokenize


def highlight(index, doc_id, field, query, open="[", close="]"):
    """The text of `field` in document `doc_id` with every occurrence of a positive query leaf
    wrapped in `open`...`close` (overlapping occurrences merged). Everything else, including
    whitespace and punctuation, is unchanged.

    KeyError if the document is not in the index; ValueError if the field is unknown.
    """
    if field not in index.fields:
        raise ValueError(f"unknown field {field!r}")
    text = index.get(doc_id)[field]
    tree = parse(query, index.fields)
    toks = tokenize(text)
    spans = []
    for leaf in positive_leaves(tree):
        if leaf.field not in (None, field):
            continue
        length = leaf.items[-1][0]
        spans.extend((p, p + length) for p in occurrence_starts(index, leaf, doc_id, field))
    merged = []
    for first, last in sorted(spans):
        if merged and first <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], last)
        else:
            merged.append([first, last])
    out, pos = [], 0
    for first, last in merged:
        start, end = toks[first].start, toks[last].end
        out.append(text[pos:start])
        out.append(open + text[start:end] + close)
        pos = end
    out.append(text[pos:])
    return "".join(out)
