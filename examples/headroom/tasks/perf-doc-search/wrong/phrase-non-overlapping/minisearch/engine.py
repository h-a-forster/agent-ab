"""Batch full-text search.

See README.md for the query language and ranking rules.
"""

import heapq
import re
from bisect import bisect_left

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
    ("prefix", token) or ("phrase", (token, ...))."""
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
            clause = ("phrase", tuple(tokens))
        elif prefix:
            clause = ("prefix", tokens[0])
        else:
            clause = ("term", tokens[0])
        (excluded if negate else required).append(clause)
    return required, excluded


class _Index:
    def __init__(self, docs):
        self.tokens = []
        self.postings = {}  # token -> {doc index: count}
        for index, (_, text) in enumerate(docs):
            tokens = tokenize(text)
            self.tokens.append(tokens)
            for token in tokens:
                slot = self.postings.get(token)
                if slot is None:
                    self.postings[token] = {index: 1}
                else:
                    slot[index] = slot.get(index, 0) + 1
        self.vocabulary = sorted(self.postings)
        self.cache = {}

    def counts(self, clause):
        """{doc index: count} for the documents where `clause` counts at least 1."""
        hit = self.cache.get(clause)
        if hit is not None:
            return hit
        kind, value = clause
        if kind == "term":
            hit = self.postings.get(value, {})
        elif kind == "prefix":
            hit = {}
            vocabulary = self.vocabulary
            position = bisect_left(vocabulary, value)
            while position < len(vocabulary) and vocabulary[position].startswith(value):
                for doc, count in self.postings[vocabulary[position]].items():
                    hit[doc] = hit.get(doc, 0) + count
                position += 1
        else:
            lists = [self.postings.get(token) for token in value]
            hit = {}
            if all(lists):
                smallest = min(lists, key=len)
                width = len(value)
                first = value[0]
                for doc in smallest:
                    if not all(doc in other for other in lists):
                        continue
                    tokens = self.tokens[doc]
                    n = 0
                    p = 0
                    while p <= len(tokens) - width:
                        if tokens[p] == first and tuple(tokens[p:p + width]) == value:
                            n += 1
                            p += width
                        else:
                            p += 1
                    if n:
                        hit[doc] = n
        self.cache[clause] = hit
        return hit


def search(docs, queries, limit=10):
    """Run each query against `docs` ((doc_id, text) pairs); return one list of doc ids per
    query, best first."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a non-negative int")
    docs = list(docs)
    index = _Index(docs)
    results = []
    for query in queries:
        required, excluded = _parse(query)
        if not required:
            results.append([])
            continue
        maps = [index.counts(clause) for clause in required]
        smallest = min(maps, key=len)
        others = [m for m in maps if m is not smallest]
        blocked = [index.counts(clause) for clause in excluded]
        scored = []
        for doc in smallest:
            if any(doc not in m for m in others) or any(doc in b for b in blocked):
                continue
            score = sum(m[doc] for m in maps)
            scored.append((-score, len(index.tokens[doc]), doc))
        best = heapq.nsmallest(limit, scored)
        results.append([docs[doc][0] for _, _, doc in best])
    return results
