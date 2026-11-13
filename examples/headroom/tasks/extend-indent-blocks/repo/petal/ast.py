"""Syntax tree nodes. Every node records the line it starts on."""

from dataclasses import dataclass, field


@dataclass
class Program:
    body: list


@dataclass
class Block:
    body: list
    line: int = 0


@dataclass
class Let:
    name: str
    value: object
    line: int = 0


@dataclass
class Assign:
    name: str
    value: object
    line: int = 0


@dataclass
class SetIndex:
    target: object
    index: object
    value: object
    line: int = 0


@dataclass
class Print:
    value: object
    line: int = 0


@dataclass
class If:
    branches: list  # [(condition, Block), ...] for if and each elif
    otherwise: object = None  # Block or None
    line: int = 0


@dataclass
class While:
    condition: object
    body: Block
    line: int = 0


@dataclass
class FnDef:
    name: str
    params: list
    body: Block
    line: int = 0


@dataclass
class Return:
    value: object = None
    line: int = 0


@dataclass
class ExprStmt:
    expr: object
    line: int = 0


@dataclass
class Literal:
    value: object
    line: int = 0


@dataclass
class ListLit:
    items: list = field(default_factory=list)
    line: int = 0


@dataclass
class Var:
    name: str
    line: int = 0


@dataclass
class Index:
    target: object
    index: object
    line: int = 0


@dataclass
class Call:
    callee: object
    args: list
    line: int = 0


@dataclass
class Unary:
    op: str
    operand: object
    line: int = 0


@dataclass
class Binary:
    op: str
    left: object
    right: object
    line: int = 0


@dataclass
class Logical:
    op: str  # "and" / "or"
    left: object
    right: object
    line: int = 0
