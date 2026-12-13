"""Parsing of unit expressions and quantities."""

import re
from fractions import Fraction

from .errors import ParseError
from .units import Unit

_NUMBER = re.compile(r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)")
_SYMBOL = re.compile(r"[A-Za-zµ]+")
_EXPONENT = re.compile(r"\^([+-]?\d+)")


def _tokens(text):
    """Split a unit expression into (op, symbol, exponent) triples."""
    pos = 0
    n = len(text)
    op = "*"
    first = True
    out = []
    while True:
        while pos < n and text[pos] == " ":
            pos += 1
        if pos >= n:
            if not first:
                raise ParseError(f"unit expression ends with an operator: {text!r}")
            return out
        if first and text[pos] == "1":
            pos += 1
            symbol = None
        else:
            m = _SYMBOL.match(text, pos)
            if not m:
                raise ParseError(f"expected a unit symbol at {pos} in {text!r}")
            symbol = m.group()
            pos = m.end()
        exp = 1
        m = _EXPONENT.match(text, pos)
        if m:
            if symbol is None:
                raise ParseError("'1' cannot have an exponent")
            exp = int(m.group(1))
            if exp == 0:
                raise ParseError("exponent 0 is not allowed")
            pos = m.end()
        out.append((op, symbol, exp))
        first = False
        while pos < n and text[pos] == " ":
            pos += 1
        if pos >= n:
            return out
        if text[pos] in "*·":
            op = "*"
        elif text[pos] == "/":
            op = "/"
        else:
            raise ParseError(f"unexpected {text[pos]!r} in unit {text!r}")
        pos += 1


def parse_unit(text):
    """Parse a unit expression such as ``"km/h"`` or ``"kg*m^2/s^2"``."""
    if isinstance(text, Unit):
        return text
    if not isinstance(text, str):
        raise TypeError("unit must be a string or Unit")
    text = text.strip()
    tokens = _tokens(text)
    if len(tokens) == 1 and tokens[0][1] is None:
        return Unit()
    unit = Unit()
    for op, symbol, exp in tokens:
        if symbol is None:
            if op != "*" or unit.terms:
                raise ParseError("'1' is only allowed as the first factor")
            continue
        factor = Unit(((symbol, exp),))
        unit = unit * factor if op == "*" else unit / factor
    return unit


def parse_number(text):
    m = _NUMBER.fullmatch(text)
    if not m:
        raise ParseError(f"not a number: {text!r}")
    return Fraction(m.group(1))


def parse_quantity(text):
    """Parse ``"<number> <unit>"`` into a Quantity."""
    from .quantity import Quantity

    if not isinstance(text, str):
        raise TypeError("parse_quantity expects a string")
    m = _NUMBER.match(text)
    if not m:
        raise ParseError(f"quantity must start with a number: {text!r}")
    value = Fraction(m.group(1))
    unit = parse_unit(text[m.end():])
    return Quantity(value, unit)
