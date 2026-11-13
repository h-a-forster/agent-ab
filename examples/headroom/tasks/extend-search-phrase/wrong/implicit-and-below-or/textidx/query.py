"""Query parsing: query text to a query tree.

Grammar (NOT binds tightest, then AND - explicit or implied by adjacency - then OR):

    query   := or_expr
    or_expr := and_expr ("OR" and_expr)*
    and_expr:= unary (["AND"] unary)*
    unary   := "NOT" unary | primary
    primary := WORD | PHRASE | "(" or_expr ")"

Operands that hold no indexable term are empty (None) and drop out of the tree.
"""

from dataclasses import dataclass

from .tokenize import tokenize


class QueryError(ValueError):
    """The query text is not a valid query."""


@dataclass(frozen=True)
class Leaf:
    """A term or phrase: `items` are (offset, term) pairs, the first offset 0."""

    field: object
    items: tuple

    @property
    def label(self):
        if len(self.items) == 1:
            body = self.items[0][1]
        else:
            words, prev = [], None
            for offset, term in self.items:
                if prev is not None:
                    words.extend(["_"] * (offset - prev - 1))
                words.append(term)
                prev = offset
            body = '"' + " ".join(words) + '"'
        return f"{self.field}:{body}" if self.field else body


@dataclass(frozen=True)
class And:
    children: tuple


@dataclass(frozen=True)
class Or:
    children: tuple


@dataclass(frozen=True)
class Not:
    child: object


_OPERATORS = ("AND", "OR", "NOT")


def _phrase_end(query, start):
    end = query.find('"', start + 1)
    if end < 0:
        raise QueryError("unterminated phrase")
    return end


def _lex(query, fields):
    tokens, i, n = [], 0, len(query)
    while i < n:
        c = query[i]
        if c.isspace():
            i += 1
        elif c in "()":
            tokens.append((c, None, None))
            i += 1
        elif c == '"':
            end = _phrase_end(query, i)
            tokens.append(("PHRASE", None, query[i + 1:end]))
            i = end + 1
        else:
            j = i
            while j < n and not query[j].isspace() and query[j] not in '()"':
                j += 1
            word, i = query[i:j], j
            if word in _OPERATORS:
                tokens.append(("OP", word, None))
                continue
            name, colon, rest = word.partition(":")
            if colon and name in fields:
                if rest:
                    tokens.append(("WORD", name, rest))
                elif i < n and query[i] == '"':
                    end = _phrase_end(query, i)
                    tokens.append(("PHRASE", name, query[i + 1:end]))
                    i = end + 1
                else:
                    raise QueryError(f"field {name!r} needs a word or phrase")
            else:
                tokens.append(("WORD", None, word))
    return tokens


def _combine(cls, parts):
    parts = [p for p in parts if p is not None]
    if not parts:
        return None
    if len(parts) == 1:
        return parts[0]
    return cls(tuple(parts))


def _word(field, text):
    leaves = [Leaf(field, ((0, tok.term),)) for tok in tokenize(text) if not tok.stop]
    return _combine(And, leaves)


def _phrase(field, text):
    toks = tokenize(text)
    while toks and toks[0].stop:
        toks.pop(0)
    while toks and toks[-1].stop:
        toks.pop()
    if not toks:
        return None
    first = toks[0].position
    return Leaf(field, tuple((tok.position - first, tok.term) for tok in toks if not tok.stop))


class _Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def is_op(self, name):
        tok = self.peek()
        return tok is not None and tok[0] == "OP" and tok[1] == name

    def parse(self):
        node = self.seq()
        if self.peek() is not None:
            raise QueryError("unexpected " + repr(self.peek()[0]))
        return node

    def seq(self):
        parts = [self.or_expr()]
        while True:
            tok = self.peek()
            if tok is not None and (tok[0] in ("WORD", "PHRASE", "(") or self.is_op("NOT")):
                parts.append(self.or_expr())
            else:
                break
        return _combine(And, parts)

    def or_expr(self):
        parts = [self.and_expr()]
        while self.is_op("OR"):
            self.pos += 1
            parts.append(self.and_expr())
        return _combine(Or, parts)

    def and_expr(self):
        parts = [self.unary()]
        while True:
            tok = self.peek()
            if self.is_op("AND"):
                self.pos += 1
                parts.append(self.unary())
            else:
                break
        return _combine(And, parts)

    def unary(self):
        if self.is_op("NOT"):
            self.pos += 1
            child = self.unary()
            return None if child is None else Not(child)
        return self.primary()

    def primary(self):
        tok = self.peek()
        if tok is None:
            raise QueryError("missing operand")
        kind = tok[0]
        if kind == "(":
            self.pos += 1
            node = self.seq()
            if self.peek() is None or self.peek()[0] != ")":
                raise QueryError("missing )")
            self.pos += 1
            return node
        if kind == "WORD":
            self.pos += 1
            return _word(tok[1], tok[2])
        if kind == "PHRASE":
            self.pos += 1
            return _phrase(tok[1], tok[2])
        raise QueryError("missing operand")


def parse(query, fields=()):
    """The query tree of `query` (None for an empty query). `fields` are the field names that
    may scope a word or phrase."""
    if not isinstance(query, str):
        raise TypeError(f"query must be a str, not {type(query).__name__}")
    tokens = _lex(query, fields)
    if not tokens:
        return None
    return _Parser(tokens).parse()


def positive_leaves(node):
    """Distinct leaves not under any NOT, in order of first appearance."""
    out = []

    def visit(n):
        if n is None or isinstance(n, Not):
            return
        if isinstance(n, Leaf):
            if n not in out:
                out.append(n)
            return
        for child in n.children:
            visit(child)

    visit(node)
    return out
