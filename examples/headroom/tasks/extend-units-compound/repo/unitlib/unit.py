"""Named units: a symbol, a scale factor to the coherent SI unit, and a dimension."""

from __future__ import annotations

from .dimension import Dimension
from .errors import IncompatibleUnitsError


class Unit:
    """A named unit such as ``m``, ``N`` or ``ft``.

    ``scale`` is the size of one of this unit in the coherent SI unit of its dimension
    (``ft`` has scale 0.3048 because one foot is 0.3048 m). ``si`` marks units that accept
    SI prefixes. Units are immutable and compare equal when their symbols are equal.
    """

    __slots__ = ("_symbol", "_scale", "_dimension", "_si")

    def __init__(self, symbol: str, scale: float, dimension: Dimension, si: bool = False):
        self._symbol = symbol
        self._scale = float(scale)
        self._dimension = dimension
        self._si = bool(si)

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def scale(self) -> float:
        return self._scale

    @property
    def dimension(self) -> Dimension:
        return self._dimension

    @property
    def si(self) -> bool:
        return self._si

    def is_compatible(self, other: "Unit") -> bool:
        """True when ``other`` measures the same dimension, so values can be converted."""
        return self._dimension == other.dimension

    def conversion_factor(self, other: "Unit") -> float:
        """The number to multiply a value in this unit by to express it in ``other``."""
        if not self.is_compatible(other):
            raise IncompatibleUnitsError(
                f"cannot convert {self._symbol} ({self._dimension}) to "
                f"{other.symbol} ({other.dimension})")
        return self._scale / other.scale

    def __eq__(self, other) -> bool:
        if not isinstance(other, Unit):
            return NotImplemented
        return self._symbol == other._symbol

    def __hash__(self) -> int:
        return hash(self._symbol)

    def __str__(self) -> str:
        return self._symbol

    def __repr__(self) -> str:
        return f"Unit({self._symbol!r})"
