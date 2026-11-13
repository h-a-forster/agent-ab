"""Matching and BM25 scoring."""

import math

from .query import parse_query


def _phrase_docs(index, rel_terms):
    first_term, first_off = rel_terms[0]
    out = set()
    for doc_id, positions in index.postings(first_term).items():
        for start in positions:
            anchor = start - first_off
            ok = True
            for term, off in rel_terms[1:]:
                if anchor + off not in index.postings(term).get(doc_id, ()):
                    ok = False
                    break
            if ok:
                out.add(doc_id)
                break
    return out


def _clause_docs(index, clause):
    if clause.kind == "term":
        return set(index.postings(clause.terms[0][0]))
    if clause.kind == "phrase":
        return _phrase_docs(index, clause.terms)
    docs = set()
    for term in index.expand_prefix(clause.terms[0]):
        docs.update(index.postings(term))
    return docs


def _scoring_terms(index, clauses):
    terms = []
    for clause in clauses:
        if clause.negated:
            continue
        if clause.kind == "prefix":
            new = index.expand_prefix(clause.terms[0])
        else:
            new = [t for t, _ in clause.terms]
        for t in new:
            if t not in terms:
                terms.append(t)
    return terms


def bm25(index, term, doc_id):
    n = len(index)
    df = len(index.postings(term))
    tf = index.term_freq(term, doc_id)
    if tf == 0 or df == 0:
        return 0.0
    idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
    norm = 1 - index.b + index.b * index.doc_length(doc_id) / index.avg_doc_length
    return idf * tf * (index.k1 + 1) / (tf + index.k1 * norm)


def run_search(index, query, limit=None):
    clauses = parse_query(query)
    positive = [c for c in clauses if not c.negated]
    if not positive:
        return []
    matching = None
    for clause in positive:
        docs = _clause_docs(index, clause)
        matching = docs if matching is None else matching & docs
    for clause in clauses:
        if clause.negated:
            matching -= _clause_docs(index, clause)
    terms = _scoring_terms(index, clauses)
    results = []
    for doc_id in index.doc_ids():
        if doc_id in matching:
            score = sum(bm25(index, t, doc_id) for t in terms)
            results.append((doc_id, score))
    results.sort(key=lambda r: (r[1], r[0]), reverse=True)
    if limit is not None:
        results = results[:limit]
    return results
