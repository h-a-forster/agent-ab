"""Errors raised while lexing, parsing or running a petal program."""


class PetalError(Exception):
    """Base class. ``line`` and ``col`` are 1-based source positions (``None`` if unknown)."""

    def __init__(self, message, line=None, col=None):
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col

    def __str__(self):
        if self.line is None:
            return self.message
        if self.col is None:
            return f"line {self.line}: {self.message}"
        return f"line {self.line}, col {self.col}: {self.message}"


class LexError(PetalError):
    """The source contains text that is not a valid token."""


class IndentError(LexError):
    """Indentation at bracket depth 0 breaks the block rules."""


class ParseError(PetalError):
    """The tokens do not form a valid program."""


class PetalRuntimeError(PetalError):
    """Evaluation failed (type error, unknown name, step limit, ...)."""


def format_error(source, error):
    """A human-readable report: the message, then the offending line with a caret."""
    text = str(error)
    if error.line is None:
        return text
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not 1 <= error.line <= len(lines):
        return text
    src = lines[error.line - 1]
    caret = " " * ((error.col or 1) - 1) + "^"
    return f"{text}\n    {src}\n    {caret}"
