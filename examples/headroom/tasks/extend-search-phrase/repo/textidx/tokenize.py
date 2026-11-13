"""Turning text into tokens.

A token is a maximal run of ASCII letters and digits; everything else separates tokens. Terms
are lower-cased. Every token, stopwords included, gets the next position (0, 1, 2, ...), so
positions keep the gaps where stopwords were. `start`/`end` are character offsets into the
original text (`text[start:end]` is the token as written).
"""

import re
from dataclasses import dataclass

STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "in", "is", "it", "of", "on", "or",
    "the", "to", "with",
})

_TOKEN = re.compile(r"[0-9A-Za-z]+")


@dataclass(frozen=True)
class Token:
    term: str
    position: int
    start: int
    end: int

    @property
    def stop(self):
        return self.term in STOPWORDS


def tokenize(text):
    """All tokens of `text` in order, stopwords included."""
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, not {type(text).__name__}")
    return [Token(m.group().lower(), i, m.start(), m.end())
            for i, m in enumerate(_TOKEN.finditer(text))]


def terms(text):
    """The indexable terms of `text` in order (stopwords removed, duplicates kept)."""
    return [tok.term for tok in tokenize(text) if not tok.stop]
