"""Why a document scored what it did."""

from .query import parse, positive_leaves
from .rank import leaf_score


def explain(index, doc_id, query):
    """[(label, contribution), ...] for the positive leaves of `query` that contribute to
    document `doc_id`, in order of first appearance. KeyError if the document is unknown."""
    if doc_id not in index:
        raise KeyError(doc_id)
    out = []
    for leaf in positive_leaves(parse(query, index.fields)):
        contribution = leaf_score(index, leaf, doc_id)
        if contribution:
            out.append((leaf.label, contribution))
    return out
