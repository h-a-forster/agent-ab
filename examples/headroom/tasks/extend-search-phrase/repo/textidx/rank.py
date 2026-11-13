"""Scoring and ranking."""

import math
from typing import NamedTuple

from .query import parse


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


def rank(scored, limit=None):
    """Sort (doc_id, score) pairs by score descending, then doc id ascending; keep `limit`."""
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)
                              or limit < 0):
        raise ValueError(f"bad limit {limit!r}")
    hits = sorted((Hit(doc_id, score) for doc_id, score in scored),
                  key=lambda hit: (-hit.score, hit.doc_id))
    return hits if limit is None else hits[:limit]


def search(index, query, limit=None):
    """Documents containing every query term, best first, as a list of Hit."""
    query_terms = parse(query)
    if not query_terms:
        return rank([], limit)
    docs = None
    for term in query_terms:
        found = set(index.postings(term))
        docs = found if docs is None else docs & found
    scored = [(doc_id, sum(term_score(index, doc_id, t) for t in query_terms))
              for doc_id in docs]
    return rank(scored, limit)
