"""Text normalisation and tokenisation."""

import re
import unicodedata

STOP_WORDS = frozenset(
    "a an and are as at be by for from in is it of on or the to with".split()
)

TOKEN_RE = re.compile(r"[^\W_]+")


def normalize(text):
    """NFKD, drop combining marks, casefold."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.casefold()


def words(text):
    """All tokens of ``text`` in order, stop words included."""
    return TOKEN_RE.findall(normalize(text))


def tokenize(text):
    """Return ``(term, position)`` pairs for the non-stop-word tokens of ``text``."""
    kept = [w for w in words(text) if w not in STOP_WORDS]
    return [(w, i) for i, w in enumerate(kept)]


def single_term(word):
    """Normalise a single query/lookup word to its first token, or None."""
    toks = words(word)
    return toks[0] if toks else None
