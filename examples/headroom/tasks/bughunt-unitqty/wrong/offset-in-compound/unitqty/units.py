"""Units as products of prefixed unit symbols raised to integer powers."""

from fractions import Fraction

from .dimensions import DIMENSIONLESS
from .registry import lookup


class Unit:
    """An immutable product of ``(symbol, exponent)`` terms.

    Terms keep the order in which their symbols first appeared; terms with
    exponent 0 never exist.
    """

    __slots__ = ("_terms",)

    def __init__(self, terms=()):
        merged = {}
        for symbol, exp in terms:
            if not isinstance(exp, int):
                raise TypeError("unit exponents must be integers")
            lookup(symbol)  # validate early
            merged[symbol] = merged.get(symbol, 0) + exp
        self._terms = tuple((s, e) for s, e in merged.items() if e != 0)

    @property
    def terms(self):
        return self._terms

    # -- derived properties -------------------------------------------------

    @property
    def dimension(self):
        dim = DIMENSIONLESS
        for symbol, exp in self._terms:
            _, udef = lookup(symbol)
            dim = dim * udef.dimension ** exp
        return dim

    @property
    def scale(self):
        """Factor that converts a value in this unit to SI base units."""
        scale = Fraction(1)
        for symbol, exp in self._terms:
            factor, udef = lookup(symbol)
            scale *= (factor * udef.scale) ** exp
        return scale

    @property
    def offset(self):
        """Offset of a bare degC/degF unit; 0 for every other unit."""
        for symbol, exp in self._terms:
            _, udef = lookup(symbol)
            if udef.offset and exp == 1:
                return udef.offset
        return Fraction(0)

    @property
    def is_offset(self):
        return self.offset != 0

    def is_dimensionless(self):
        return self.dimension.is_dimensionless()

    # -- algebra ------------------------------------------------------------

    def __mul__(self, other):
        if not isinstance(other, Unit):
            return NotImplemented
        return Unit(self._terms + other._terms)

    def __truediv__(self, other):
        if not isinstance(other, Unit):
            return NotImplemented
        return Unit(self._terms + tuple((s, -e) for s, e in other._terms))

    def __pow__(self, n):
        if not isinstance(n, int):
            return NotImplemented
        if n == 0:
            return Unit()
        return Unit(tuple((s, e * n) for s, e in self._terms))

    def __eq__(self, other):
        if not isinstance(other, Unit):
            return NotImplemented
        return dict(self._terms) == dict(other._terms)

    def __hash__(self):
        return hash(frozenset(self._terms))

    # -- text ---------------------------------------------------------------

    def __str__(self):
        num = []
        den = []
        for symbol, exp in self._terms:
            if exp > 0:
                num.append(symbol if exp == 1 else f"{symbol}^{exp}")
            else:
                den.append(symbol if exp == -1 else f"{symbol}^{-exp}")
        if not num and not den:
            return ""
        text = "*".join(num) if num else "1"
        for part in den:
            text += "/" + part
        return text

    def __repr__(self):
        return f"Unit({str(self)!r})"
