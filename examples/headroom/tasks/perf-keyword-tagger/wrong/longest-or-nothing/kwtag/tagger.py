"""Leftmost-longest whole-word phrase tagging.

See README.md for the rules.
"""

_FOLD = {chr(c): chr(c + 32) for c in range(ord("A"), ord("Z") + 1)}
_NO_LABEL = object()
_SPACE = None  # trie edge for "a run of one or more whitespace characters"


def _is_word_char(ch):
    return ch.isalnum() or ch == "_"


def _build(keywords):
    """Trie of folded phrases. A node is [children, label]; children maps a folded char (or
    _SPACE) to a node; label is the label of the first phrase ending there, else _NO_LABEL."""
    root = [{}, _NO_LABEL]
    fold = _FOLD.get
    for phrase, label in keywords:
        words = phrase.split()
        if not words:
            continue
        node = root
        for index, word in enumerate(words):
            if index > 0:
                node = node[0].setdefault(_SPACE, [{}, _NO_LABEL])
            for ch in word:
                key = fold(ch, ch)
                node = node[0].setdefault(key, [{}, _NO_LABEL])
        if node[1] is _NO_LABEL:
            node[1] = label
    return root


def tag(text, keywords):
    """Return (start, end, label) spans of keyword phrases found in `text`.

    `keywords` is an iterable of (phrase, label) pairs.
    """
    root = _build(keywords)
    fold = _FOLD.get
    root_children = root[0]
    n = len(text)
    word_flags = [ch.isalnum() or ch == "_" for ch in text]
    spans = []
    i = 0
    while i < n:
        if i > 0 and word_flags[i - 1]:
            i += 1
            continue
        ch = text[i]
        node = root_children.get(fold(ch, ch))
        if node is None:
            i += 1
            continue
        pos = i + 1
        best_end = -1
        best_label = None
        while True:
            if node[1] is not _NO_LABEL:
                best_end = pos
                best_label = node[1]
            if pos >= n:
                break
            ch = text[pos]
            children = node[0]
            if ch.isspace():
                nxt = children.get(_SPACE)
                if nxt is None:
                    # A phrase character can itself never be whitespace.
                    break
                pos += 1
                while pos < n and text[pos].isspace():
                    pos += 1
                if pos >= n:
                    break
                ch = text[pos]
                node = nxt[0].get(fold(ch, ch))
                if node is None:
                    break
                pos += 1
            else:
                node = children.get(fold(ch, ch))
                if node is None:
                    break
                pos += 1
        if best_end < 0 or (best_end < n and word_flags[best_end]):
            i += 1
        else:
            spans.append((i, best_end, best_label))
            i = best_end
    return spans
