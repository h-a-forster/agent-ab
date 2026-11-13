"""Why a document scored what it did."""

from .query import parse
from .rank import term_score


def explain(index, doc_id, query):
    """[(label, contribution), ...] for the query terms that occur in document `doc_id`.

    One entry per query term with a non-zero contribution, in query order; the label is the
    term. The contributions add up to the document's score for `query` (whether or not the
    document matches the query as a whole). KeyError if the document is not in the index.
    """
    if doc_id not in index:
        raise KeyError(doc_id)
    out = []
    for term in parse(query):
        contribution = term_score(index, doc_id, term)
        if contribution:
            out.append((term, contribution))
    return out
