"""Matching, scoring and ranking."""

import math
from typing import NamedTuple

from .query import And, Leaf, Not, Or, parse, positive_leaves


class Hit(NamedTuple):
    doc_id: str
    score: float


def idf(index, term):
    """1 + ln(N / df): N documents in the index, df of them contain `term`. 0.0 if df is 0."""
    df = index.doc_freq(term)
    if df == 0:
        return 0.0
    return 1.0 + math.log(len(index) / df)


def term_score(index, doc_id, term):
    """Sum over fields of (occurrences of `term` in the field) * (field boost) * idf(term)."""
    weight = idf(index, term)
    return sum(len(index.positions(term, doc_id, field)) * boost * weight
               for field, boost in index.fields.items())


def leaf_fields(index, leaf):
    return [leaf.field] if leaf.field else list(index.fields)


def occurrence_starts(index, leaf, doc_id, field):
    """Positions in `field` where `leaf` occurs (every start, overlaps included)."""
    starts = index.positions(leaf.items[0][1], doc_id, field)
    rest = [(offset, set(index.positions(term, doc_id, field)))
            for offset, term in leaf.items[1:]]
    return [p for p in starts if all(p + offset in found for offset, found in rest)]


def leaf_score(index, leaf, doc_id):
    weight = sum(idf(index, term) for _offset, term in leaf.items)
    count = sum(len(occurrence_starts(index, leaf, doc_id, field)) * index.fields[field]
                for field in leaf_fields(index, leaf))
    return count * weight


def matches(index, node):
    """Set of doc ids matching query tree `node`."""
    if isinstance(node, Leaf):
        candidates = index.postings(node.items[0][1])
        return {doc_id for doc_id in candidates
                if any(occurrence_starts(index, node, doc_id, field)
                       for field in leaf_fields(index, node))}
    if isinstance(node, Not):
        return set(index.ids()) - matches(index, node.child)
    sets = [matches(index, child) for child in node.children]
    if isinstance(node, And):
        return set.intersection(*sets)
    if isinstance(node, Or):
        return set.union(*sets)
    raise TypeError(node)


def rank(scored, limit=None):
    """Sort (doc_id, score) pairs by score descending, then doc id ascending; keep `limit`."""
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)
                              or limit < 0):
        raise ValueError(f"bad limit {limit!r}")
    hits = sorted((Hit(doc_id, score) for doc_id, score in scored),
                  key=lambda hit: (-hit.score, hit.doc_id))
    return hits if limit is None else hits[:limit]


def search(index, query, limit=None):
    """Documents matching `query`, best first, as a list of Hit."""
    tree = parse(query, index.fields)
    if tree is None:
        return rank([], limit)
    leaves = positive_leaves(tree)
    scored = [(doc_id, sum((leaf_score(index, leaf, doc_id) for leaf in leaves), 0.0))
              for doc_id in matches(index, tree)]
    return rank(scored, limit)
