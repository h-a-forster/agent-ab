"""Tree-walking evaluator."""

from . import ast
from .errors import PetalRuntimeError
from .parser import parse

DEFAULT_MAX_STEPS = 100_000


class Function:
    def __init__(self, name, params, body, closure):
        self.name = name
        self.params = params
        self.body = body
        self.closure = closure


class Builtin:
    def __init__(self, name, arity, fn):
        self.name = name
        self.arity = arity
        self.fn = fn


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class Env:
    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent

    def find(self, name):
        env = self
        while env is not None:
            if name in env.vars:
                return env
            env = env.parent
        return None


def truthy(value):
    return value not in (False, None, 0, "") and value != []


def show(value, nested=False):
    """How ``print`` writes a value."""
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "nil"
    if isinstance(value, str):
        return '"' + value + '"' if nested else value
    if isinstance(value, list):
        return "[" + ", ".join(show(v, nested=True) for v in value) + "]"
    if isinstance(value, (Function, Builtin)):
        return f"<fn {value.name}>"
    return str(value)


def _type_name(value):
    if isinstance(value, bool):
        return "bool"
    if value is None:
        return "nil"
    if isinstance(value, int):
        return "int"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "list"
    return "fn"


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


class Interpreter:
    def __init__(self, max_steps=DEFAULT_MAX_STEPS):
        self.output = []
        self.steps = 0
        self.max_steps = max_steps
        self.globals = Env()
        for name, arity, fn in (
            ("len", 1, self._len),
            ("push", 2, self._push),
            ("str", 1, lambda v, line: show(v)),
        ):
            self.globals.vars[name] = Builtin(name, arity, fn)

    def tick(self, line):
        self.steps += 1
        if self.steps > self.max_steps:
            raise PetalRuntimeError("step limit exceeded", line)

    # -- builtins -----------------------------------------------------------------

    @staticmethod
    def _len(value, line):
        if not isinstance(value, (str, list)):
            raise PetalRuntimeError(f"len() of {_type_name(value)}", line)
        return len(value)

    @staticmethod
    def _push(target, value, line):
        if not isinstance(target, list):
            raise PetalRuntimeError(f"push() onto {_type_name(target)}", line)
        target.append(value)
        return None

    # -- statements ---------------------------------------------------------------

    def run(self, program):
        self.exec_body(program.body, self.globals)
        return self.output

    def exec_body(self, body, env):
        for stmt in body:
            self.execute(stmt, env)

    def execute(self, node, env):
        self.tick(node.line)
        if isinstance(node, ast.Let):
            if node.name in env.vars:
                raise PetalRuntimeError(f"{node.name!r} already declared in this block", node.line)
            env.vars[node.name] = self.evaluate(node.value, env)
        elif isinstance(node, ast.Assign):
            scope = env.find(node.name)
            if scope is None:
                raise PetalRuntimeError(f"assignment to undeclared {node.name!r}", node.line)
            scope.vars[node.name] = self.evaluate(node.value, env)
        elif isinstance(node, ast.SetIndex):
            target = self.evaluate(node.target, env)
            index = self.evaluate(node.index, env)
            value = self.evaluate(node.value, env)
            self._check_index(target, index, node.line, store=True)
            target[index] = value
        elif isinstance(node, ast.Print):
            self.output.append(show(self.evaluate(node.value, env)))
        elif isinstance(node, ast.If):
            for condition, block in node.branches:
                if truthy(self.evaluate(condition, env)):
                    self.exec_body(block.body, Env(env))
                    break
            else:
                if node.otherwise is not None:
                    self.exec_body(node.otherwise.body, Env(env))
        elif isinstance(node, ast.While):
            while truthy(self.evaluate(node.condition, env)):
                self.exec_body(node.body.body, Env(env))
                self.tick(node.line)
        elif isinstance(node, ast.FnDef):
            if node.name in env.vars:
                raise PetalRuntimeError(f"{node.name!r} already declared in this block", node.line)
            env.vars[node.name] = Function(node.name, node.params, node.body, env)
        elif isinstance(node, ast.Return):
            raise _Return(None if node.value is None else self.evaluate(node.value, env))
        elif isinstance(node, ast.ExprStmt):
            self.evaluate(node.expr, env)
        else:  # pragma: no cover
            raise TypeError(f"unknown statement {node!r}")

    # -- expressions --------------------------------------------------------------

    def evaluate(self, node, env):
        if isinstance(node, ast.Literal):
            return node.value
        if isinstance(node, ast.Var):
            scope = env.find(node.name)
            if scope is None:
                raise PetalRuntimeError(f"unknown name {node.name!r}", node.line)
            return scope.vars[node.name]
        if isinstance(node, ast.ListLit):
            return [self.evaluate(item, env) for item in node.items]
        if isinstance(node, ast.Index):
            target = self.evaluate(node.target, env)
            index = self.evaluate(node.index, env)
            self._check_index(target, index, node.line)
            return target[index]
        if isinstance(node, ast.Call):
            callee = self.evaluate(node.callee, env)
            args = [self.evaluate(a, env) for a in node.args]
            return self.call(callee, args, node.line)
        if isinstance(node, ast.Unary):
            value = self.evaluate(node.operand, env)
            if node.op == "not":
                return not truthy(value)
            if not _is_int(value):
                raise PetalRuntimeError(f"cannot negate {_type_name(value)}", node.line)
            return -value
        if isinstance(node, ast.Logical):
            left = self.evaluate(node.left, env)
            if node.op == "and":
                return self.evaluate(node.right, env) if truthy(left) else left
            return left if truthy(left) else self.evaluate(node.right, env)
        if isinstance(node, ast.Binary):
            return self.binary(node.op, self.evaluate(node.left, env),
                               self.evaluate(node.right, env), node.line)
        raise TypeError(f"unknown expression {node!r}")  # pragma: no cover

    @staticmethod
    def _check_index(target, index, line, store=False):
        if not isinstance(target, list) and (store or not isinstance(target, str)):
            raise PetalRuntimeError(f"cannot index {_type_name(target)}", line)
        if not _is_int(index):
            raise PetalRuntimeError("index must be an int", line)
        if not 0 <= index < len(target):
            raise PetalRuntimeError(f"index {index} out of range", line)

    def binary(self, op, a, b, line):
        if op == "==":
            return _type_name(a) == _type_name(b) and a == b
        if op == "!=":
            return not (_type_name(a) == _type_name(b) and a == b)
        if op == "+":
            if _is_int(a) and _is_int(b):
                return a + b
            if isinstance(a, str) and isinstance(b, str):
                return a + b
            if isinstance(a, list) and isinstance(b, list):
                return a + b
        elif op in ("<", "<=", ">", ">="):
            if (_is_int(a) and _is_int(b)) or (isinstance(a, str) and isinstance(b, str)):
                return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
        elif _is_int(a) and _is_int(b):
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if b == 0:
                raise PetalRuntimeError("division by zero", line)
            return a // b if op == "/" else a % b
        raise PetalRuntimeError(
            f"unsupported operands for {op}: {_type_name(a)} and {_type_name(b)}", line)

    def call(self, callee, args, line):
        if isinstance(callee, Builtin):
            if len(args) != callee.arity:
                raise PetalRuntimeError(f"{callee.name}() takes {callee.arity} arguments", line)
            return callee.fn(*args, line)
        if not isinstance(callee, Function):
            raise PetalRuntimeError(f"cannot call {_type_name(callee)}", line)
        if len(args) != len(callee.params):
            raise PetalRuntimeError(
                f"{callee.name}() takes {len(callee.params)} arguments, got {len(args)}", line)
        env = Env(callee.closure)
        env.vars.update(zip(callee.params, args))
        try:
            self.exec_body(callee.body.body, env)
        except _Return as ret:
            return ret.value
        return None


def run(source, max_steps=DEFAULT_MAX_STEPS):
    """Parse and run ``source``; return the list of lines written by ``print``."""
    program = parse(source)
    return Interpreter(max_steps).run(program)
