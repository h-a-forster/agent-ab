"""Entries, the sorted bibliography, year disambiguation and in-text citations."""

from dataclasses import dataclass, field
from string import ascii_lowercase

from .authors import intext_authors, reference_authors
from .errors import CitationError
from .folding import key_stem, title_key
from .names import identity, parse_name, sort_key
from .pages import format_pages, is_range


@dataclass
class Entry:
    """One work. ``authors`` holds name strings in any form ``parse_name`` accepts."""

    authors: list
    year: object  # int, or None for "n.d."
    title: str
    container: str = ""
    volume: str = ""
    pages: str = ""
    key: object = None  # str, or None to generate one
    names: list = field(default=None, init=False, repr=False, compare=False)


def _year_sort(year):
    return (0, 0) if year is None else (1, year)


class Bibliography:
    def __init__(self, entries):
        self._entries = []
        self._by_key = {}
        explicit = [e.key for e in entries if e.key is not None]
        if len(set(explicit)) != len(explicit):
            raise CitationError("duplicate key")
        taken = set(explicit)
        for entry in entries:
            if not entry.authors:
                raise CitationError("an entry needs at least one author")
            entry.names = [parse_name(a) for a in entry.authors]
            if entry.key is None:
                stem = key_stem(entry.names[0].family) + (str(entry.year) if entry.year is not None else "nd")
                key, n = stem, 1
                while key in taken:
                    n += 1
                    key = f"{stem}-{n}"
                entry.key = key
                taken.add(key)
            self._entries.append(entry)
            self._by_key[entry.key] = entry
        self._order = sorted(range(len(self._entries)), key=self._sort_tuple)
        self._suffix = self._disambiguate()

    # -- ordering -------------------------------------------------------------
    def _sort_tuple(self, index):
        e = self._entries[index]
        return (tuple(sort_key(n) for n in e.names), _year_sort(e.year), title_key(e.title), index)

    def _disambiguate(self):
        groups = {}
        for index, e in enumerate(self._entries):
            group = (tuple(identity(n) for n in e.names), e.year)
            groups.setdefault(group, []).append(index)
        suffix = {}
        for members in groups.values():
            if len(members) < 2:
                continue
            members.sort(key=lambda i: (title_key(self._entries[i].title), i))
            for letter, i in zip(ascii_lowercase, members):
                suffix[self._entries[i].key] = letter
        return suffix

    # -- public API ----------------------------------------------------------
    def keys(self):
        """Entry keys in bibliography order."""
        return [self._entries[i].key for i in self._order]

    def entry(self, key):
        try:
            return self._by_key[key]
        except KeyError:
            raise CitationError(f"unknown key {key!r}") from None

    def year_label(self, key):
        """``"2020"``, ``"2020a"``, ``"n.d."`` or ``"n.d.-a"``."""
        e = self.entry(key)
        letter = self._suffix.get(key, "")
        if e.year is None:
            return "n.d.-" + letter if letter else "n.d."
        return f"{e.year}{letter}"

    def reference(self, key):
        """One formatted reference-list entry (see README.md)."""
        e = self.entry(key)
        out = f"{reference_authors(e.names)} ({self.year_label(key)}). {e.title}"
        if not e.title.endswith((".", "?", "!")):
            out += "."
        if e.container:
            out += " " + e.container
            if e.volume:
                out += ", " + e.volume
            if e.pages:
                out += ", " + format_pages(e.pages, "full")
            out += "."
        return out

    def format(self):
        """All references in bibliography order."""
        return [self.reference(k) for k in self.keys()]

    def label(self, key):
        """In-text author label: ``"Smith"``, ``"Smith & Jones"``, ``"Smith et al."``."""
        return intext_authors(self.entry(key).names)

    def cite(self, key, locator=None):
        """``"(Smith, 2020a)"``, ``"(Smith, 2020a, p. 5)"``, ``"(Smith, 2020a, pp. 5\u20139)"``."""
        out = f"({self.label(key)}, {self.year_label(key)}"
        if locator is not None:
            if is_range(locator):
                out += ", pp. " + format_pages(locator, "full")
            else:
                out += ", p. " + locator.strip()
        return out + ")"

    def cite_many(self, keys):
        """Several works in one citation, in bibliography order, adjacent equal labels merged."""
        wanted = set()
        for k in keys:
            self.entry(k)
            wanted.add(k)
        if not wanted:
            raise CitationError("nothing to cite")
        groups = []
        for k in self.keys():
            if k not in wanted:
                continue
            label = self.label(k)
            if groups and groups[-1][0] == label:
                groups[-1][1].append(self.year_label(k))
            else:
                groups.append((label, [self.year_label(k)]))
        return "(" + "; ".join(f"{label}, {', '.join(years)}" for label, years in groups) + ")"
