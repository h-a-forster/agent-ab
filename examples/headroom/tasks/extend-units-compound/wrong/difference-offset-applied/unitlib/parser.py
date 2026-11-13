"""``parse_unit``: unit text such as ``kg*m/s^2`` to a ``Unit``."""

from __future__ import annotations

from .errors import UnitParseError
from .unit import DIMENSIONLESS_UNIT, Unit


def _tokens(text: str) -> list:
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            out.append(("ws", text[i:j]))
            i = j
        elif ch.isalpha() or ch == "_":
            j = i
            while j < n and (text[j].isalpha() or text[j] == "_"):
                j += 1
            out.append(("sym", text[i:j]))
            i = j
        elif ch in "*/^":
            out.append((ch, ch))
            i += 1
        elif ch == "-" or ("0" <= ch <= "9"):
            j = i + 1
            while j < n and "0" <= text[j] <= "9":
                j += 1
            out.append(("num", text[i:j]))
            i = j
        else:
            raise UnitParseError(f"unexpected character {ch!r} in unit {text!r}")
    # Whitespace is only allowed next to an operator.
    result = []
    for k, (kind, value) in enumerate(out):
        if kind != "ws":
            result.append((kind, value))
            continue
        prev = out[k - 1][0] if k > 0 else None
        nxt = out[k + 1][0] if k + 1 < len(out) else None
        if prev not in ("*", "/", "^") and nxt not in ("*", "/", "^"):
            raise UnitParseError(f"unexpected whitespace in unit {text!r}")
    return result


def parse_unit(text, registry=None) -> Unit:
    """Parse unit text; see the README for the grammar and symbol resolution."""
    if not isinstance(text, str):
        raise TypeError("parse_unit expects a string")
    if registry is None:
        from .registry import DEFAULT_REGISTRY
        registry = DEFAULT_REGISTRY
    stripped = text.strip()
    toks = _tokens(stripped)
    if not toks:
        raise UnitParseError("empty unit text")
    pos = 0

    def factor(first: bool):
        nonlocal pos
        if pos >= len(toks):
            raise UnitParseError(f"missing factor in {text!r}")
        kind, value = toks[pos]
        pos += 1
        if kind == "num":
            if first and value == "1":
                if pos < len(toks) and toks[pos][0] == "^":
                    raise UnitParseError(f"1 cannot have an exponent in {text!r}")
                return None
            raise UnitParseError(f"unexpected number {value!r} in {text!r}")
        if kind != "sym":
            raise UnitParseError(f"unexpected {value!r} in {text!r}")
        exp = 1
        if pos < len(toks) and toks[pos][0] == "^":
            pos += 1
            if pos >= len(toks) or toks[pos][0] != "num":
                raise UnitParseError(f"missing exponent in {text!r}")
            raw = toks[pos][1]
            pos += 1
            digits = raw[1:] if raw.startswith("-") else raw
            if not digits or int(raw) == 0:
                raise UnitParseError(f"bad exponent {raw!r} in {text!r}")
            exp = int(raw)
        return value, exp

    pieces = []  # (symbol, exponent) with sign applied
    first = factor(True)
    if first is not None:
        pieces.append(first)
    while pos < len(toks):
        kind, value = toks[pos]
        pos += 1
        if kind not in ("*", "/"):
            raise UnitParseError(f"expected * or / in {text!r}, got {value!r}")
        item = factor(False)
        sym, exp = item
        pieces.append((sym, exp if kind == "*" else -exp))
    # Resolve symbols only after the whole text is known to be well formed.
    result = DIMENSIONLESS_UNIT
    for sym, exp in pieces:
        unit = registry.resolve(sym)
        result = result * (unit ** exp)
    return result
