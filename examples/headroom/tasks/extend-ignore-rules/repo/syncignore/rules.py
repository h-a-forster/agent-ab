"""Ignore patterns: one glob per pattern, matched against a single file or directory name."""

from .glob import compile_glob


class Pattern:
    """A compiled ignore pattern.

    `text` is a glob for one name (see `glob.py`). Surrounding whitespace is stripped.
    Patterns containing `/` or starting with `!` are not supported and raise ValueError,
    as does an empty pattern.
    """

    __slots__ = ("text", "_regex")

    def __init__(self, text):
        if not isinstance(text, str):
            raise ValueError("pattern must be a string")
        text = text.strip()
        if not text:
            raise ValueError("empty pattern")
        if "/" in text:
            raise ValueError(f"patterns cannot contain '/': {text!r}")
        if text.startswith("!"):
            raise ValueError(f"negated patterns are not supported: {text!r}")
        self.text = text
        self._regex = compile_glob(text)

    def matches_name(self, name):
        return self._regex.fullmatch(name) is not None

    def __repr__(self):
        return f"Pattern({self.text!r})"

    def __eq__(self, other):
        return isinstance(other, Pattern) and other.text == self.text

    def __hash__(self):
        return hash(self.text)


def parse_patterns(lines):
    """Patterns from an iterable of lines; blank lines and `#` comments are skipped."""
    patterns = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        patterns.append(Pattern(stripped))
    return patterns
