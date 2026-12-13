"""Tokens -> syntax tree (recursive descent)."""

from . import ast
from .errors import ParseError
from .lexer import tokenize

COMPARISONS = ("==", "!=", "<", "<=", ">", ">=")
SEPARATORS = ("NEWLINE", ";")


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    # -- helpers ------------------------------------------------------------------

    def peek(self, offset=0):
        return self.tokens[min(self.pos + offset, len(self.tokens) - 1)]

    def at(self, *kinds):
        return self.peek().kind in kinds

    def next(self):
        tok = self.peek()
        if tok.kind != "EOF":
            self.pos += 1
        return tok

    def error(self, message, tok=None):
        tok = tok or self.peek()
        raise ParseError(message, tok.line, tok.col)

    def expect(self, kind, what=None):
        if not self.at(kind):
            self.error(f"expected {what or repr(kind)}, found {self.describe(self.peek())}")
        return self.next()

    @staticmethod
    def describe(tok):
        if tok.kind in ("NAME", "INT", "STR"):
            return f"{tok.kind.lower()} {tok.value!r}"
        if tok.kind in ("NEWLINE", "EOF"):
            return "end of line" if tok.kind == "NEWLINE" else "end of input"
        return repr(tok.kind)

    def skip_separators(self):
        while self.at(*SEPARATORS):
            self.next()

    # -- statements ---------------------------------------------------------------

    def program(self):
        body = self.statements(("EOF",))
        self.expect("EOF", "end of input")
        return ast.Program(body)

    def statements(self, end):
        """Statements separated by NEWLINE or ';' until a token whose kind is in ``end``."""
        body = []
        self.skip_separators()
        while not self.at(*end):
            body.append(self.statement())
            if self.at(*end):
                break
            if self.tokens[self.pos - 1].kind == "DEDENT":
                continue  # an indented block ends its statement
            if not self.at(*SEPARATORS):
                self.error(f"expected end of statement, found {self.describe(self.peek())}")
            self.skip_separators()
        return body

    def block(self):
        if self.at(":"):
            start = self.next()
            if not self.at("NEWLINE"):
                self.error("':' must end the line")
            self.next()
            if not self.at("INDENT"):
                self.error("expected an indented block")
            self.next()
            body = self.statements(("DEDENT", "EOF"))
            self.expect("DEDENT", "end of the indented block")
            return ast.Block(body, start.line)
        start = self.expect("{", "'{' or ':'")
        body = self.statements(("}", "EOF"))
        self.expect("}", "'}'")
        return ast.Block(body, start.line)

    def statement(self):
        tok = self.peek()
        kind = tok.kind
        if kind == "let":
            self.next()
            name = self.expect("NAME", "a name").value
            self.expect("=", "'='")
            return ast.Let(name, self.expression(), tok.line)
        if kind == "print":
            self.next()
            return ast.Print(self.expression(), tok.line)
        if kind == "return":
            self.next()
            if self.at(*SEPARATORS, "}", "EOF"):
                return ast.Return(None, tok.line)
            return ast.Return(self.expression(), tok.line)
        if kind == "if":
            return self.if_statement()
        if kind == "while":
            self.next()
            condition = self.expression()
            return ast.While(condition, self.block(), tok.line)
        if kind == "fn":
            return self.function()
        return self.simple_statement()

    def if_statement(self):
        tok = self.expect("if")
        branches = [(self.expression(), self.block())]
        otherwise = None
        while self.at("elif"):
            self.next()
            branches.append((self.expression(), self.block()))
        if self.at("else"):
            self.next()
            otherwise = self.block()
        return ast.If(branches, otherwise, tok.line)

    def function(self):
        tok = self.expect("fn")
        name = self.expect("NAME", "a function name").value
        self.expect("(", "'('")
        params = []
        if not self.at(")"):
            while True:
                param = self.expect("NAME", "a parameter name")
                if param.value in params:
                    self.error(f"duplicate parameter {param.value!r}", param)
                params.append(param.value)
                if not self.at(","):
                    break
                self.next()
        self.expect(")", "')'")
        return ast.FnDef(name, params, self.block(), tok.line)

    def simple_statement(self):
        tok = self.peek()
        expr = self.expression()
        if self.at("="):
            eq = self.next()
            value = self.expression()
            if isinstance(expr, ast.Var):
                return ast.Assign(expr.name, value, tok.line)
            if isinstance(expr, ast.Index):
                return ast.SetIndex(expr.target, expr.index, value, tok.line)
            self.error("cannot assign to this expression", eq)
        return ast.ExprStmt(expr, tok.line)

    # -- expressions --------------------------------------------------------------

    def expression(self):
        return self.or_expr()

    def or_expr(self):
        left = self.and_expr()
        while self.at("or"):
            tok = self.next()
            left = ast.Logical("or", left, self.and_expr(), tok.line)
        return left

    def and_expr(self):
        left = self.not_expr()
        while self.at("and"):
            tok = self.next()
            left = ast.Logical("and", left, self.not_expr(), tok.line)
        return left

    def not_expr(self):
        if self.at("not"):
            tok = self.next()
            return ast.Unary("not", self.not_expr(), tok.line)
        return self.comparison()

    def comparison(self):
        left = self.additive()
        if self.at(*COMPARISONS):
            tok = self.next()
            left = ast.Binary(tok.kind, left, self.additive(), tok.line)
            if self.at(*COMPARISONS):
                self.error("comparisons cannot be chained")
        return left

    def additive(self):
        left = self.multiplicative()
        while self.at("+", "-"):
            tok = self.next()
            left = ast.Binary(tok.kind, left, self.multiplicative(), tok.line)
        return left

    def multiplicative(self):
        left = self.unary()
        while self.at("*", "/", "%"):
            tok = self.next()
            left = ast.Binary(tok.kind, left, self.unary(), tok.line)
        return left

    def unary(self):
        if self.at("-"):
            tok = self.next()
            return ast.Unary("-", self.unary(), tok.line)
        return self.postfix()

    def postfix(self):
        expr = self.primary()
        while self.at("(", "["):
            tok = self.next()
            if tok.kind == "(":
                args = []
                if not self.at(")"):
                    while True:
                        args.append(self.expression())
                        if not self.at(","):
                            break
                        self.next()
                self.expect(")", "')'")
                expr = ast.Call(expr, args, tok.line)
            else:
                index = self.expression()
                self.expect("]", "']'")
                expr = ast.Index(expr, index, tok.line)
        return expr

    def primary(self):
        tok = self.peek()
        if tok.kind in ("INT", "STR"):
            self.next()
            return ast.Literal(tok.value, tok.line)
        if tok.kind in ("true", "false"):
            self.next()
            return ast.Literal(tok.kind == "true", tok.line)
        if tok.kind == "nil":
            self.next()
            return ast.Literal(None, tok.line)
        if tok.kind == "NAME":
            self.next()
            return ast.Var(tok.value, tok.line)
        if tok.kind == "(":
            self.next()
            expr = self.expression()
            self.expect(")", "')'")
            return expr
        if tok.kind == "[":
            self.next()
            items = []
            if not self.at("]"):
                while True:
                    items.append(self.expression())
                    if not self.at(","):
                        break
                    self.next()
            self.expect("]", "']'")
            return ast.ListLit(items, tok.line)
        self.error(f"unexpected {self.describe(tok)}")


def parse(source):
    """Tokenize all of ``source`` first, then parse it into an ``ast.Program``."""
    return Parser(tokenize(source)).program()
