"""Source text -> list of tokens."""

from .errors import IndentError, LexError
from .tokens import CLOSERS, KEYWORDS, OPENERS, OPERATORS_1, OPERATORS_2, Token

ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"'}


def _is_digit(c):
    return "0" <= c <= "9"


def _is_name_start(c):
    return c == "_" or "a" <= c <= "z" or "A" <= c <= "Z"


def _is_name_char(c):
    return _is_name_start(c) or _is_digit(c)


class Lexer:
    def __init__(self, source):
        # \r\n and lone \r are line breaks too.
        self.src = source.replace("\r\n", "\n").replace("\r", "\n")
        self.i = 0
        self.line = 1
        self.col = 1
        self.tokens = []
        self.brackets = []  # open ( and [ with their positions
        self.braces = 0  # open { (matching is left to the parser)
        self.indents = [0]
        self.indent_char = None
        self.line_start = True  # at the start of a line that will be measured
        self.header_line = None  # line of the ':' when the previous line was a header

    def error(self, message, line=None, col=None):
        raise LexError(message, line or self.line, col or self.col)

    def peek(self, offset=0):
        j = self.i + offset
        return self.src[j] if j < len(self.src) else ""

    def advance(self, n=1):
        for _ in range(n):
            if self.src[self.i] == "\n":
                self.line += 1
                self.col = 1
            else:
                self.col += 1
            self.i += 1

    def add(self, kind, value, line, col):
        self.tokens.append(Token(kind, value, line, col))

    def depth(self):
        return len(self.brackets) + self.braces

    def end_line(self):
        """A NEWLINE token at depth 0 (or inside braces) ends a logical line."""
        if self.depth() == 0:
            last = self.tokens[-1] if self.tokens else None
            self.header_line = last.line if last is not None and last.kind == ":" else None
            self.line_start = True
        self.add("NEWLINE", None, self.line, self.col)

    def measure(self):
        """Handle the indentation of a line starting at depth 0. Returns False for a blank
        or comment-only line, which has been consumed entirely."""
        start = self.i
        while self.peek() in (" ", "\t") and self.peek() != "":
            self.advance()
        c = self.peek()
        run = self.src[start:self.i]
        if " " in run and "\t" in run:
            raise IndentError("indentation mixes tabs and spaces", self.line, 1)
        if c in ("", "\n", "#"):
            while self.peek() not in ("", "\n"):
                self.advance()
            if self.peek() == "\n":
                self.advance()
            return False
        run = self.src[start:self.i]
        line = self.line
        if " " in run and "\t" in run:
            raise IndentError("indentation mixes tabs and spaces", line, 1)
        if run:
            if self.indent_char is None:
                self.indent_char = run[0]
            elif run[0] != self.indent_char:
                raise IndentError("inconsistent use of tabs and spaces", line, 1)
        level = len(run)
        self.line_start = False
        if self.header_line is not None:
            if level <= self.indents[-1]:
                raise IndentError("expected an indented block", line, 1)
            self.indents.append(level)
            self.header_line = None
            self.add("INDENT", None, line, self.col)
            return True
        if level > self.indents[-1]:
            raise IndentError("unexpected indent", line, 1)
        while self.indents[-1] > level:
            self.indents.pop()
            self.add("DEDENT", None, line, self.col)
        if self.indents[-1] != level:
            raise IndentError("inconsistent dedent", line, 1)
        return True

    def run(self):
        while self.i < len(self.src):
            if self.line_start:
                self.measure()
                continue
            c = self.peek()
            if c == "\n":
                if not self.brackets:
                    self.end_line()
                self.advance()
            elif c == "\\":
                if self.peek(1) != "\n":
                    self.error("stray backslash")
                self.advance(2)
            elif c in " \t":
                self.advance()
            elif c == "#":
                while self.i < len(self.src) and self.peek() != "\n":
                    self.advance()
            elif _is_digit(c):
                self.number()
            elif c == '"':
                self.string()
            elif _is_name_start(c):
                self.name()
            else:
                self.operator()
        if self.brackets:
            kind, line, col = self.brackets[-1]
            self.error(f"unclosed {kind!r}", line, col)
        if self.tokens and self.tokens[-1].kind != "NEWLINE":
            self.end_line()
        if self.header_line is not None:
            raise IndentError("expected an indented block", self.header_line)
        while len(self.indents) > 1:
            self.indents.pop()
            self.add("DEDENT", None, self.line, self.col)
        self.add("EOF", None, self.line, self.col)
        return self.tokens

    def number(self):
        line, col, start = self.line, self.col, self.i
        while _is_digit(self.peek()):
            self.advance()
        if _is_name_char(self.peek()):
            self.error("bad number literal", line, col)
        self.add("INT", int(self.src[start:self.i]), line, col)

    def string(self):
        line, col = self.line, self.col
        self.advance()
        out = []
        while True:
            c = self.peek()
            if c == "" or c == "\n":
                self.error("unterminated string", line, col)
            if c == '"':
                self.advance()
                break
            if c == "\\":
                esc = self.peek(1)
                if esc not in ESCAPES:
                    self.error(f"bad escape \\{esc}")
                out.append(ESCAPES[esc])
                self.advance(2)
                continue
            out.append(c)
            self.advance()
        self.add("STR", "".join(out), line, col)

    def name(self):
        line, col, start = self.line, self.col, self.i
        while _is_name_char(self.peek()):
            self.advance()
        word = self.src[start:self.i]
        if word in KEYWORDS:
            self.add(word, None, line, col)
        else:
            self.add("NAME", word, line, col)

    def operator(self):
        line, col = self.line, self.col
        two = self.peek() + self.peek(1)
        if two in OPERATORS_2:
            self.advance(2)
            self.add(two, None, line, col)
            return
        c = self.peek()
        if c not in OPERATORS_1:
            self.error(f"unexpected character {c!r}")
        if c == "{":
            self.braces += 1
        elif c == "}":
            self.braces = max(0, self.braces - 1)
        elif c in OPENERS:
            self.brackets.append((c, line, col))
        elif c in CLOSERS:
            if not self.brackets or self.brackets[-1][0] != CLOSERS[c]:
                self.error(f"unmatched {c!r}")
            self.brackets.pop()
        self.advance()
        self.add(c, None, line, col)


def tokenize(source):
    """Return the complete token list for ``source``; it always ends with ``NEWLINE``, ``EOF``
    (just ``EOF`` for an empty program)."""
    return Lexer(source).run()
