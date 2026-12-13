"""Rule lines: parsing and matching."""

import re

from .glob import translate_tokens


class Rule:
    __slots__ = ("source", "line", "text", "negated", "dir_only", "anchored", "_regex")

    def __init__(self, source, line, text, negated, dir_only, anchored, regex):
        self.source = source
        self.line = line
        self.text = text
        self.negated = negated
        self.dir_only = dir_only
        self.anchored = anchored
        self._regex = regex

    def matches(self, rel, is_dir):
        if self.dir_only and not is_dir:
            return False
        target = rel if self.anchored else rel.rsplit("/", 1)[-1]
        return self._regex.fullmatch(target) is not None

    def __repr__(self):
        return f"Rule({self.source!r}, {self.line}, {self.text!r})"


SLASH = ("/", False)
STAR = ("*", False)


def _split_segments(tokens):
    segments = [[]]
    for token in tokens:
        if token == SLASH:
            segments.append([])
        else:
            segments[-1].append(token)
    return segments


def _anchored_regex(tokens):
    segments = _split_segments(tokens)
    out = []
    last = len(segments) - 1
    for i, segment in enumerate(segments):
        if segment == [STAR, STAR]:
            if i == last:
                if out and out[-1] == "/":
                    out.pop()
                out.append("(?:/.+)?" if out else ".+")
            else:
                out.append("(?:[^/]+/)*")
            continue
        out.append(translate_tokens(segment))
        if i != last:
            out.append("/")
    return "".join(out)


def parse_line(raw, source=None, line=0):
    """The Rule for one line, or None when the line is not a rule."""
    text = raw
    while text and text[-1] in " \t" and not (len(text) >= 2 and text[-2] == "\\"):
        text = text[:-1]
    if not text or text[0] == "#":
        return None
    pattern = text
    negated = pattern[0] == "!"
    if negated:
        pattern = pattern[1:]
    tokens = []
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\":
            if i + 1 == len(pattern):
                return None
            tokens.append((pattern[i + 1], True))
            i += 2
        else:
            tokens.append((ch, False))
            i += 1
    dir_only = bool(tokens) and tokens[-1] == SLASH
    if dir_only:
        tokens.pop()
    anchored = SLASH in tokens
    if anchored and tokens[0] == SLASH:
        tokens.pop(0)
    if not tokens:
        return None
    regex = _anchored_regex(tokens) if anchored else translate_tokens(tokens)
    return Rule(source, line, text, negated, dir_only, anchored, re.compile(regex, re.DOTALL))


def split_lines(text):
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [ln[:-1] if ln.endswith("\r") else ln for ln in lines]


def parse_rules(text, source=None):
    rules = []
    for number, raw in enumerate(split_lines(text), 1):
        rule = parse_line(raw, source, number)
        if rule is not None:
            rules.append(rule)
    return rules
