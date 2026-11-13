"""The inverted index."""

import copy

from .tokenize import tokenize


class Index:
    """Documents made of named text fields, indexed by term.

    `fields` maps each field name to its boost (a positive number); documents may only use
    these fields, and a field a document leaves out counts as empty text.
    """

    def __init__(self, fields):
        if not fields:
            raise ValueError("an index needs at least one field")
        for name, boost in fields.items():
            if not isinstance(name, str) or not name:
                raise ValueError(f"bad field name {name!r}")
            if isinstance(boost, bool) or not isinstance(boost, (int, float)) or boost <= 0:
                raise ValueError(f"bad boost for field {name!r}: {boost!r}")
        self.fields = dict(fields)
        self._docs = {}        # doc_id -> {field: text}, every field present
        self._postings = {}    # term -> {doc_id: {field: [positions]}}

    # -- documents ----------------------------------------------------------------------------

    def _validate(self, doc_id, fields):
        if not isinstance(doc_id, str) or not doc_id:
            raise ValueError(f"bad document id {doc_id!r}")
        unknown = sorted(set(fields) - set(self.fields))
        if unknown:
            raise ValueError(f"unknown field(s) {unknown}")
        for name, text in fields.items():
            if not isinstance(text, str):
                raise ValueError(f"field {name!r} must be a str")

    def add(self, doc_id, fields):
        """Add a new document. Adding an id that is already present is a ValueError."""
        self._validate(doc_id, fields)
        if doc_id in self._docs:
            raise ValueError(f"document {doc_id!r} already exists")
        doc = {name: fields.get(name, "") for name in self.fields}
        self._docs[doc_id] = doc
        for name, text in doc.items():
            for tok in tokenize(text):
                if tok.stop:
                    continue
                by_doc = self._postings.setdefault(tok.term, {})
                by_doc.setdefault(doc_id, {}).setdefault(name, []).append(tok.position)

    def remove(self, doc_id):
        """Remove a document. KeyError if it is not in the index."""
        doc = self._docs.pop(doc_id)
        for text in doc.values():
            for tok in tokenize(text):
                by_doc = self._postings.get(tok.term)
                if by_doc is None:
                    continue
                by_doc.pop(doc_id, None)
                if not by_doc:
                    del self._postings[tok.term]

    def update(self, doc_id, fields):
        """Replace a document completely. KeyError if it is not in the index; invalid fields
        raise ValueError and leave the old document in place."""
        self._validate(doc_id, fields)
        if doc_id not in self._docs:
            raise KeyError(doc_id)
        self.remove(doc_id)
        self.add(doc_id, fields)

    def get(self, doc_id):
        """A copy of the document's fields (every field of the index, "" if it was left out)."""
        return dict(self._docs[doc_id])

    def ids(self):
        return sorted(self._docs)

    def __len__(self):
        return len(self._docs)

    def __contains__(self, doc_id):
        return doc_id in self._docs

    # -- terms --------------------------------------------------------------------------------

    def terms(self):
        """Sorted vocabulary: every term that occurs in at least one document."""
        return sorted(self._postings)

    def doc_freq(self, term):
        """Number of documents containing `term` in any field (0 if none)."""
        return len(self._postings.get(term, {}))

    def postings(self, term):
        """{doc_id: {field: [positions]}} for `term`, as a copy; {} if the term is unknown.

        Only fields where the term occurs appear, and positions are increasing.
        """
        return copy.deepcopy(self._postings.get(term, {}))

    def positions(self, term, doc_id, field):
        """Positions of `term` in one field of one document (a new list, possibly empty)."""
        return list(self._postings.get(term, {}).get(doc_id, {}).get(field, ()))

    # -- searching ----------------------------------------------------------------------------

    def search(self, query, limit=None):
        from .rank import search
        return search(self, query, limit)
