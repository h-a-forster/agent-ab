"""Batch full-text search.

See README.md for the query language and ranking rules.
"""

import re

STOPWORDS = frozenset({"a", "an", "and", "are", "as", "at", "be", "by", "for", "in", "is",
                       "it", "of", "on", "or", "the", "to", "was", "with"})
_SPLIT = re.compile(r"[^0-9a-z]+")
_CHUNK = re.compile(r'(-?)"([^"]*)"|(\S+)')


def tokenize(text):
    """Lowercase, split on anything that is not an ASCII letter or digit, drop tokens shorter
    than two characters and stopwords."""
    return [t for t in _SPLIT.split(text.lower()) if len(t) >= 2 and t not in STOPWORDS]


def _parse(query):
    """Return (required, excluded) clause lists. A clause is ("term", token),
    ("prefix", token) or ("phrase", [token, ...])."""
    required = []
    excluded = []
    for match in _CHUNK.finditer(query):
        negate, quoted, bare = match.groups()
        if bare is not None:
            negate = "-" if bare.startswith("-") else ""
            body = bare[1:] if negate else bare
            prefix = body.endswith("*")
            if prefix:
                body = body[:-1]
        else:
            body = quoted
            prefix = False
        tokens = tokenize(body)
        if not tokens:
            continue
        if len(tokens) > 1:
            clause = ("phrase", tokens)
        elif prefix:
            clause = ("prefix", tokens[0])
        else:
            clause = ("term", tokens[0])
        (excluded if negate else required).append(clause)
    return required, excluded


def _count(clause, tokens):
    kind, value = clause
    if kind == "term":
        return tokens.count(value)
    if kind == "prefix":
        return sum(1 for t in tokens if t.startswith(value))
    width = len(value)
    return sum(1 for p in range(len(tokens) - width + 1) if tokens[p:p + width] == value)


def search(docs, queries, limit=10):
    """Run each query against `docs` ((doc_id, text) pairs); return one list of doc ids per
    query, best first."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a non-negative int")
    docs = list(docs)
    tokenized = [tokenize(text) for _, text in docs]  # tokenize each document once
    results = []
    for query in queries:
        required, excluded = _parse(query)
        if not required:
            results.append([])
            continue
        scored = []
        for index, (doc_id, text) in enumerate(docs):
            tokens = tokenized[index]
            if any(_count(clause, tokens) for clause in excluded):
                continue
            counts = [_count(clause, tokens) for clause in required]
            if not all(counts):
                continue
            scored.append((-sum(counts), len(tokens), index, doc_id))
        scored.sort()
        results.append([item[3] for item in scored[:limit]])
    return results
