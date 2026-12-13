"""Leftmost-longest whole-word phrase tagging.

See README.md for the rules.
"""


def _is_word_char(ch):
    return ch.isalnum() or ch == "_"


def _fold(ch):
    """ASCII-only case folding: A-Z become a-z, every other character is kept."""
    if "A" <= ch <= "Z":
        return chr(ord(ch) + 32)
    return ch


def _match_at(text, start, words):
    """End index of `words` matched at `start`, or None.

    Words are separated in the text by a run of one or more whitespace characters.
    """
    pos = start
    n = len(text)
    for index, word in enumerate(words):
        if index > 0:
            if pos >= n or not text[pos].isspace():
                return None
            while pos < n and text[pos].isspace():
                pos += 1
        for ch in word:
            if pos >= n or _fold(text[pos]) != _fold(ch):
                return None
            pos += 1
    return pos


def tag(text, keywords):
    """Return (start, end, label) spans of keyword phrases found in `text`.

    `keywords` is an iterable of (phrase, label) pairs.
    """
    by_first = {}
    for phrase, label in keywords:
        words = phrase.split()
        if words:
            by_first.setdefault(_fold(words[0][0]), []).append((words, label))
    spans = []
    n = len(text)
    i = 0
    while i < n:
        if i > 0 and _is_word_char(text[i - 1]):
            i += 1
            continue
        best_end = None
        best_label = None
        for words, label in by_first.get(_fold(text[i]), ()):
            end = _match_at(text, i, words)
            if end is None:
                continue
            if end < n and _is_word_char(text[end]):
                continue
            if best_end is None or end > best_end:
                best_end = end
                best_label = label
        if best_end is None:
            i += 1
        else:
            spans.append((i, best_end, best_label))
            i = best_end
    return spans
