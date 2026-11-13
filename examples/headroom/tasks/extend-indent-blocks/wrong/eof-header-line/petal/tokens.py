"""Token kinds and the ``Token`` record."""

from dataclasses import dataclass

KEYWORDS = frozenset({
    "let", "fn", "if", "elif", "else", "while", "return", "print",
    "and", "or", "not", "true", "false", "nil",
})

# Two-character operators are tried before single characters.
OPERATORS_2 = ("==", "!=", "<=", ">=")
OPERATORS_1 = "+-*/%<>=()[]{},;:"

OPENERS = {"(": ")", "[": "]"}
CLOSERS = {")": "(", "]": "["}


@dataclass(frozen=True)
class Token:
    """``kind`` is one of ``INT``, ``STR``, ``NAME``, ``NEWLINE``, ``INDENT``, ``DEDENT``,
    ``EOF``, a keyword
    (``"if"``) or an operator/punctuation string (``"=="``, ``"{"``)."""

    kind: str
    value: object
    line: int
    col: int

    def __repr__(self):
        if self.value is None:
            return f"Token({self.kind!r} @{self.line}:{self.col})"
        return f"Token({self.kind!r}, {self.value!r} @{self.line}:{self.col})"
