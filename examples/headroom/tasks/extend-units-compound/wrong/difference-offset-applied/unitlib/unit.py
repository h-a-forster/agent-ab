"""Units: products of named (possibly prefixed) factors with integer exponents."""

from __future__ import annotations

from typing import NamedTuple

from .dimension import DIMENSIONLESS, Dimension
from .errors import IncompatibleUnitsError, OffsetUnitError


class Factor(NamedTuple):
    """One named or prefixed unit: written symbol, scale, dimension and offset."""

    symbol: str
    scale: float
    dimension: Dimension
    offset: float = 0.0


class Unit:
    """A product of factors, e.g. ``kg*m/s^2``.

    ``Unit(symbol, scale, dimension, si=False, offset=0.0)`` builds a named unit with one
    factor. Units are immutable; they compare equal when they have the same written symbols
    with the same exponents.
    """

    __slots__ = ("_parts", "_si", "_scale", "_dimension", "_offset", "_text")

    def __init__(self, symbol: str, scale: float, dimension: Dimension, si: bool = False,
                 offset: float = 0.0):
        self._init({symbol: (Factor(symbol, float(scale), dimension, float(offset)), 1)}, si)

    @classmethod
    def _from_parts(cls, parts: dict) -> "Unit":
        obj = cls.__new__(cls)
        obj._init(parts, False)
        return obj

    @classmethod
    def from_factor(cls, factor: Factor, si: bool = False) -> "Unit":
        obj = cls.__new__(cls)
        obj._init({factor.symbol: (factor, 1)}, si)
        return obj

    def _init(self, parts: dict, si: bool) -> None:
        offsets = [f for f, _ in parts.values() if f.offset != 0.0]
        if offsets and (len(parts) != 1 or next(iter(parts.values()))[1] != 1):
            raise OffsetUnitError(
                f"{offsets[0].symbol} has an offset and cannot be part of a compound unit")
        self._parts = parts
        self._si = bool(si) and len(parts) == 1
        scale = 1.0
        dim = DIMENSIONLESS
        for factor, exp in parts.values():
            scale *= factor.scale ** exp
            dim = dim * factor.dimension ** exp
        self._scale = scale
        self._dimension = dim
        self._offset = offsets[0].offset if offsets else 0.0
        self._text = _canonical(parts)

    @property
    def symbol(self) -> str:
        return self._text

    @property
    def scale(self) -> float:
        return self._scale

    @property
    def dimension(self) -> Dimension:
        return self._dimension

    @property
    def offset(self) -> float:
        return self._offset

    @property
    def si(self) -> bool:
        return self._si

    @property
    def factors(self) -> tuple:
        """``(symbol, exponent)`` pairs in canonical order."""
        return tuple((s, e) for s, e in _ordered(self._parts))

    def is_compatible(self, other: "Unit") -> bool:
        """True when ``other`` measures the same dimension, so values can be converted."""
        return self._dimension == other.dimension

    def conversion_factor(self, other: "Unit") -> float:
        """The number to multiply a value in this unit by to express it in ``other``."""
        if not self.is_compatible(other):
            raise IncompatibleUnitsError(
                f"cannot convert {self} ({self._dimension}) to {other} ({other.dimension})")
        return self._scale / other.scale

    def convert(self, value: float, other: "Unit") -> float:
        """``value`` in this unit expressed in ``other``, honouring offsets."""
        if not self.is_compatible(other):
            raise IncompatibleUnitsError(
                f"cannot convert {self} ({self._dimension}) to {other} ({other.dimension})")
        si = value * self._scale + self._offset
        return (si - other.offset) / other.scale

    def __mul__(self, other):
        if not isinstance(other, Unit):
            return NotImplemented
        return Unit._from_parts(_merge(self._parts, other._parts, 1))

    def __truediv__(self, other):
        if not isinstance(other, Unit):
            return NotImplemented
        return Unit._from_parts(_merge(self._parts, other._parts, -1))

    def __pow__(self, n):
        if isinstance(n, bool) or not isinstance(n, int):
            return NotImplemented
        if n == 1:
            return self
        if self._offset != 0.0:
            raise OffsetUnitError(f"{self} has an offset and cannot be raised to a power")
        if n == 0:
            return Unit._from_parts({})
        return Unit._from_parts({s: (f, e * n) for s, (f, e) in self._parts.items()})

    def __eq__(self, other) -> bool:
        if not isinstance(other, Unit):
            return NotImplemented
        return self._key() == other._key()

    def _key(self) -> frozenset:
        return frozenset((s, e) for s, (_, e) in self._parts.items())

    def __hash__(self) -> int:
        return hash(self._key())

    def __str__(self) -> str:
        return self._text

    def __repr__(self) -> str:
        return f"Unit({self._text!r})"



def _merge(left: dict, right: dict, sign: int) -> dict:
    parts = dict(left)
    for sym, (factor, exp) in right.items():
        if sym in parts:
            old_factor, old_exp = parts[sym]
            new = old_exp + sign * exp
            if new == 0:
                del parts[sym]
            else:
                parts[sym] = (old_factor, new)
        else:
            parts[sym] = (factor, sign * exp)
    return parts


def _ordered(parts: dict) -> list:
    items = [(s, e) for s, (_, e) in parts.items()]
    return sorted(items, key=lambda it: (it[1] < 0, -abs(it[1]), it[0]))


def _canonical(parts: dict) -> str:
    items = _ordered(parts)
    num = [_write(s, e) for s, e in items if e > 0]
    den = [_write(s, -e) for s, e in items if e < 0]
    if not num and not den:
        return "1"
    text = "*".join(num) if num else "1"
    for part in den:
        text += "/" + part
    return text


def _write(symbol: str, exp: int) -> str:
    return symbol if exp == 1 else f"{symbol}^{exp}"


DIMENSIONLESS_UNIT = Unit._from_parts({})
