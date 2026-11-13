"""The inverted index."""

import bisect

from .analysis import normalize, single_term, tokenize, tokenize_all


class Index:
    def __init__(self, k1=1.2, b=0.75):
        self.k1 = k1
        self.b = b
        self._docs = {}          # doc_id -> list of (term, position)
        self._lengths = {}       # doc_id -> number of indexed tokens
        self._postings = {}      # term -> {doc_id: [positions]}
        self._total_length = 0
        self._sorted_terms = None

    # -- documents --------------------------------------------------------------

    def add(self, doc_id, text):
        if not isinstance(doc_id, str):
            raise TypeError("doc_id must be a string")
        if doc_id in self._docs:
            raise ValueError(f"document {doc_id!r} already indexed")
        self._index(doc_id, text)

    def _index(self, doc_id, text):
        tokens = tokenize(text)
        length = len(tokenize_all(text))
        self._docs[doc_id] = tokens
        self._lengths[doc_id] = length
        self._total_length += length
        self._sorted_terms = None
        for term, pos in tokens:
            self._postings.setdefault(term, {}).setdefault(doc_id, []).append(pos)

    def remove(self, doc_id):
        if doc_id not in self._docs:
            raise KeyError(doc_id)
        tokens = self._docs.pop(doc_id)
        self._total_length -= self._lengths.pop(doc_id)
        self._sorted_terms = None
        for term, _ in tokens:
            docs = self._postings.get(term)
            if docs is None:
                continue
            docs.pop(doc_id, None)
            if not docs:
                del self._postings[term]

    def update(self, doc_id, text):
        if doc_id not in self._docs:
            raise KeyError(doc_id)
        self.remove(doc_id)
        self._index(doc_id, text)

    def __len__(self):
        return len(self._docs)

    def __contains__(self, doc_id):
        return doc_id in self._docs

    def doc_ids(self):
        return list(self._docs)

    # -- statistics -------------------------------------------------------------

    def doc_length(self, doc_id):
        return self._lengths[doc_id]

    @property
    def avg_doc_length(self):
        if not self._docs:
            return 0.0
        return self._total_length / len(self._docs)

    def doc_freq(self, word):
        term = single_term(word)
        if term is None:
            return 0
        return len(self._postings.get(term, ()))

    def term_freq(self, term, doc_id):
        return len(self._postings.get(term, {}).get(doc_id, ()))

    def postings(self, term):
        return self._postings.get(term, {})

    def positions(self, word, doc_id):
        term = single_term(word)
        if term is None:
            return []
        return sorted(self._postings.get(term, {}).get(doc_id, []))

    # -- vocabulary -------------------------------------------------------------

    def _vocabulary(self):
        if self._sorted_terms is None:
            self._sorted_terms = sorted(self._postings)
        return self._sorted_terms

    def expand_prefix(self, prefix):
        """Vocabulary terms starting with an already-normalised prefix."""
        terms = self._vocabulary()
        start = bisect.bisect_left(terms, prefix)
        out = []
        for term in terms[start:]:
            if not term.startswith(prefix):
                break
            if term in self._postings:
                out.append(term)
        return out

    def terms_with_prefix(self, prefix):
        return self.expand_prefix(normalize(prefix))

    def suggest(self, prefix, limit=5):
        terms = self.terms_with_prefix(prefix)
        terms.sort(key=lambda t: (-len(self._postings[t]), t))
        return terms[:limit]

    # -- searching --------------------------------------------------------------

    def search(self, query, limit=None):
        from .search import run_search

        return run_search(self, query, limit)

    def search_ids(self, query, limit=None):
        return [doc_id for doc_id, _ in self.search(query, limit)]

    def count(self, query):
        return len(self.search(query))


__all__ = ["Index", "normalize"]
