"""Quill stack language. See the task description for the specification."""
from __future__ import annotations

import re


class QuillError(Exception):
    def __init__(self, kind: str, output: list[str] | None = None) -> None:
        super().__init__(kind)
        self.kind = kind
        self.output = list(output or [])


RESERVED = {":", ";", "if", "else", "then", "begin", "until", "do", "loop", "recurse", "(", ")"}
_NUM = re.compile(r"-?(0[xX][0-9a-fA-F]+|[0-9]+)\Z")


def _number(tok):
    if not _NUM.match(tok):
        return None
    neg = tok.startswith("-")
    body = tok[1:] if neg else tok
    v = int(body[2:], 16) if body[:2] in ("0x", "0X") else int(body)
    return -v if neg else v


class _Syntax(Exception):
    pass


def _tokens(source):
    toks = []
    for line in source.split("\n"):
        for t in line.split():
            if t == "\\":
                break
            toks.append(t)
    out, in_comment = [], False
    for t in toks:
        if in_comment:
            if t == ")":
                in_comment = False
        elif t == "(":
            in_comment = True
        elif t == ")":
            raise _Syntax
        else:
            out.append(t)
    if in_comment:
        raise _Syntax
    return out


def _parse(toks):
    pos = 0

    def seq(stops, in_def, top):
        nonlocal pos
        nodes = []
        while pos < len(toks):
            t = toks[pos]
            if t in stops:
                pos += 1
                return nodes, t
            pos += 1
            if t == ":":
                if not top:
                    raise _Syntax
                if pos >= len(toks):
                    raise _Syntax
                name = toks[pos]
                pos += 1
                if name in RESERVED or _number(name) is not None:
                    raise _Syntax
                body, _ = seq({";"}, True, False)
                nodes.append(("def", name, body))
            elif t == "if":
                a, end = seq({"else", "then"}, in_def, False)
                b = None
                if end == "else":
                    b, _ = seq({"then"}, in_def, False)
                nodes.append(("if", a, b))
            elif t == "begin":
                body, _ = seq({"until"}, in_def, False)
                nodes.append(("begin", body))
            elif t == "do":
                body, _ = seq({"loop"}, in_def, False)
                nodes.append(("do", body))
            elif t == "recurse":
                if not in_def:
                    raise _Syntax
                nodes.append(("recurse",))
            elif t in RESERVED:
                raise _Syntax
            else:
                v = _number(t)
                nodes.append(("num", v) if v is not None else ("word", t))
        if stops:
            raise _Syntax
        return nodes, None

    nodes, _ = seq(set(), False, True)
    return nodes


BUILTINS = {"+", "-", "*", "/", "mod", "=", "<", ">", "and", "or", "not", "dup", "drop", "swap",
            "over", "rot", "pick", ".", "emit", "i", "j"}


def _tdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


class _Machine:
    def __init__(self, max_steps):
        self.stack, self.out, self.steps, self.max = [], [], 0, max_steps
        self.loops = []
        self.words = {name: ("builtin", name) for name in BUILTINS}

    def err(self, kind):
        raise QuillError(kind, self.out)

    def step(self):
        if self.steps + 1 >= self.max:
            self.err("limit")
        self.steps += 1

    def pop(self, n):
        if len(self.stack) < n:
            self.err("underflow")
        vals = self.stack[-n:]
        del self.stack[-n:]
        return vals

    def builtin(self, name):
        s = self.stack
        if name in ("+", "-", "*", "/", "mod", "=", "<", ">", "and", "or"):
            a, b = self.pop(2)
            if name in ("/", "mod") and b == 0:
                self.err("div0")
            r = {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
                 "/": lambda: _tdiv(a, b), "mod": lambda: a - b * _tdiv(a, b),
                 "=": lambda: -1 if a == b else 0, "<": lambda: -1 if a < b else 0,
                 ">": lambda: -1 if a > b else 0, "and": lambda: a & b, "or": lambda: a | b}[name]()
            s.append(r)
        elif name == "not":
            (a,) = self.pop(1)
            s.append(-1 if a == 0 else 0)
        elif name == "dup":
            (a,) = self.pop(1)
            s += [a, a]
        elif name == "drop":
            self.pop(1)
        elif name == "swap":
            a, b = self.pop(2)
            s += [b, a]
        elif name == "over":
            a, b = self.pop(2)
            s += [a, b, a]
        elif name == "rot":
            a, b, c = self.pop(3)
            s += [b, c, a]
        elif name == "pick":
            (n,) = self.pop(1)
            if n < 0:
                self.err("range")
            if n >= len(s):
                self.err("underflow")
            s.append(s[-1 - n])
        elif name == ".":
            (a,) = self.pop(1)
            self.out.append(str(a))
        elif name == "emit":
            (a,) = self.pop(1)
            if not 32 <= a <= 126:
                self.err("range")
            self.out.append(chr(a))
        elif name in ("i", "j"):
            k = 1 if name == "i" else 2
            if len(self.loops) < k:
                self.err("noloop")
            s.append(self.loops[-k])

    def compile(self, body, holder):
        out = []
        for node in body:
            kind = node[0]
            if kind == "word":
                if node[1] not in self.words:
                    self.err("undefined")
                out.append(("call", self.words[node[1]]))
            elif kind == "recurse":
                out.append(("call", holder))
            elif kind == "if":
                out.append(("if", self.compile(node[1], holder),
                            None if node[2] is None else self.compile(node[2], holder)))
            elif kind in ("begin", "do"):
                out.append((kind, self.compile(node[1], holder)))
            else:
                out.append(node)
        return out

    def call(self, entry):
        self.step()
        if entry[0] == "builtin":
            self.builtin(entry[1])
        else:
            self.execute(entry[1])

    def execute(self, nodes, top=False):
        for node in nodes:
            kind = node[0]
            if kind == "num":
                self.step()
                self.stack.append(node[1])
            elif kind == "word":  # top level only: resolve now
                if node[1] not in self.words:
                    self.err("undefined")
                self.call(self.words[node[1]])
            elif kind == "call":
                self.call(node[1])
            elif kind == "def":
                holder = ["user", None]
                holder[1] = self.compile(node[2], holder)
                self.words[node[1]] = holder
            elif kind == "if":
                (flag,) = self.pop(1)
                if flag != 0:
                    self.execute(node[1])
                elif node[2] is not None:
                    self.execute(node[2])
            elif kind == "begin":
                while True:
                    self.execute(node[1])
                    (flag,) = self.pop(1)
                    if flag != 0:
                        break
            elif kind == "do":
                start, = self.pop(1)
                limit, = self.pop(1)
                if start >= limit:
                    continue
                self.loops.append(start)
                try:
                    while True:
                        self.execute(node[1])
                        self.loops[-1] += 1
                        if self.loops[-1] >= limit:
                            break
                finally:
                    self.loops.pop()


def run(source: str, max_steps: int = 100000) -> tuple[list[int], list[str]]:
    if not isinstance(source, str):
        raise TypeError("source must be a str")
    if type(max_steps) is not int or max_steps < 0:
        raise ValueError("bad max_steps")
    try:
        nodes = _parse(_tokens(source))
    except _Syntax:
        raise QuillError("syntax") from None
    m = _Machine(max_steps)
    m.execute(nodes, top=True)
    return m.stack, m.out
