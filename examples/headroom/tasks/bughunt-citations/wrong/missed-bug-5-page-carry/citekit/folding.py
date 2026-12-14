"""Text folding used for sort keys, author identity and generated keys."""

import unicodedata

ARTICLES = ("a", "an", "the")


def fold(text):
    """Decompose (NFD), drop combining marks (category Mn), then casefold.

    ``fold("Émile") == "emile"``, ``fold("Weiß") == "weiss"``.
    """
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.casefold()


def title_key(title):
    """Folded title with one leading article (a, an, the) removed.

    Words are split on whitespace and rejoined with single spaces. The article is
    only removed when another word follows it.
    """
    words = fold(title).split()
    if len(words) > 1 and words[0] in ARTICLES:
        words = words[1:]
    return " ".join(words)


def key_stem(text):
    """Folded text reduced to the characters a-z and 0-9."""
    return "".join(ch for ch in fold(text) if ("a" <= ch <= "z") or ("0" <= ch <= "9"))
