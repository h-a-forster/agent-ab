"""Quantities: a float value together with a unit."""

from __future__ import annotations

import math

from .dimension import BASE_NAMES, Dimension
from .errors import IncompatibleUnitsError, OffsetUnitError
from .unit import DIMENSIONLESS_UNIT, Unit

_REL_TOL = 1e-9
_BASE_SYMBOLS = dict(zip(BASE_NAMES, ("m", "kg", "s", "A", "K", "mol", "cd")))
_DELTA_UNITS = {"degC": "delta_degC", "degF": "delta_degF"}


def _check_number(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"a quantity value must be an int or float, not {type(value).__name__}")
    return float(value)


def _is_number(x) -> bool:
    return not isinstance(x, bool) and isinstance(x, (int, float))


def _as_unit(unit) -> Unit:
    if isinstance(unit, Unit):
        return unit
    if isinstance(unit, str):
        from .parser import parse_unit
        return parse_unit(unit)
    raise TypeError(f"expected a Unit or a unit string, not {type(unit).__name__}")


class Quantity:
    """An immutable value with a unit, e.g. ``Quantity(3, "km/h")``.

    ``unit`` is a ``Unit`` or unit text parsed with ``parse_unit``. The value is stored as a
    float. Quantities are not hashable (equality is approximate).
    """

    __slots__ = ("_value", "_unit")
    __hash__ = None

    def __init__(self, value, unit):
        self._value = _check_number(value)
        self._unit = _as_unit(unit)

    @property
    def value(self) -> float:
        return self._value

    @property
    def unit(self) -> Unit:
        return self._unit

    @property
    def dimension(self) -> Dimension:
        return self._unit.dimension

    @property
    def _has_offset(self) -> bool:
        return self._unit.offset != 0.0

    def to(self, unit) -> "Quantity":
        """This quantity expressed in ``unit`` (a ``Unit`` or unit text)."""
        target = _as_unit(unit)
        return Quantity(self._unit.convert(self._value, target), target)

    def to_base(self) -> "Quantity":
        """This quantity in the SI base units of its dimension."""
        target = DIMENSIONLESS_UNIT
        from .registry import DEFAULT_REGISTRY
        for name, exp in zip(BASE_NAMES, self.dimension.exponents):
            if exp:
                target = target * DEFAULT_REGISTRY.get(_BASE_SYMBOLS[name]) ** exp
        return self.to(target)

    def _check_dimension(self, other: "Quantity", op: str) -> None:
        if self.dimension != other.dimension:
            raise IncompatibleUnitsError(
                f"cannot {op} {other.unit} ({other.dimension}) and {self._unit} ({self.dimension})")

    def _same_dimension(self, other: "Quantity", op: str) -> "Quantity":
        self._check_dimension(other, op)
        return other.to(self._unit)

    def _add(self, other, sign: int, op: str):
        if not isinstance(other, Quantity):
            return NotImplemented
        self._check_dimension(other, op)
        if other._has_offset:
            if not self._has_offset:
                raise OffsetUnitError(f"cannot {op} an absolute temperature to a difference")
            if sign > 0:
                raise OffsetUnitError("cannot add two absolute temperatures")
            delta = Quantity(0, _DELTA_UNITS[str(self._unit)]).unit
            return Quantity(self._value - other.to(self._unit).value, delta)
        if self._has_offset:
            diff = other._value * other._unit.scale / self._unit.scale
            return Quantity(self._value + sign * diff, self._unit)
        return Quantity(self._value + sign * other.to(self._unit).value, self._unit)

    # Addition and subtraction: same dimension only; the result uses the left unit.
    def __add__(self, other):
        return self._add(other, 1, "add")

    def __sub__(self, other):
        return self._add(other, -1, "subtract")

    def _no_offset(self, op: str) -> None:
        if self._has_offset:
            raise OffsetUnitError(f"cannot {op} an absolute temperature ({self._unit})")

    def __mul__(self, other):
        if isinstance(other, Quantity):
            self._no_offset("multiply")
            other._no_offset("multiply")
            return Quantity(self._value * other._value, self._unit * other._unit)
        if not _is_number(other):
            return NotImplemented
        self._no_offset("multiply")
        return Quantity(self._value * other, self._unit)

    __rmul__ = __mul__

    def __truediv__(self, other):
        if isinstance(other, Quantity):
            self._no_offset("divide")
            other._no_offset("divide")
            return Quantity(self._value / other._value, self._unit / other._unit)
        if not _is_number(other):
            return NotImplemented
        self._no_offset("divide")
        return Quantity(self._value / other, self._unit)

    def __rtruediv__(self, other):
        if not _is_number(other):
            return NotImplemented
        self._no_offset("divide")
        return Quantity(other / self._value, DIMENSIONLESS_UNIT / self._unit)

    def __pow__(self, n):
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("a quantity can only be raised to an int power")
        if n == 1:
            return self
        self._no_offset("raise to a power")
        return Quantity(self._value ** n, self._unit ** n)

    def __neg__(self):
        return Quantity(-self._value, self._unit)

    def __pos__(self):
        return self

    def __abs__(self):
        return Quantity(abs(self._value), self._unit)

    # Comparisons convert the right operand into the left unit.
    def __eq__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        if self.dimension != other.dimension:
            return False
        return math.isclose(self._value, other.to(self._unit).value, rel_tol=_REL_TOL)

    def _compare(self, other) -> tuple:
        if not isinstance(other, Quantity):
            raise TypeError(f"cannot compare a Quantity with {type(other).__name__}")
        theirs = self._same_dimension(other, "compare").value
        return self._value, theirs, self == other

    def __lt__(self, other):
        mine, theirs, equal = self._compare(other)
        return not equal and mine < theirs

    def __le__(self, other):
        mine, theirs, equal = self._compare(other)
        return equal or mine < theirs

    def __gt__(self, other):
        mine, theirs, equal = self._compare(other)
        return not equal and mine > theirs

    def __ge__(self, other):
        mine, theirs, equal = self._compare(other)
        return equal or mine > theirs

    def __str__(self) -> str:
        if not self._unit.factors:
            return str(self._value)
        return f"{self._value} {self._unit}"

    def __repr__(self) -> str:
        return f"Quantity({self._value!r}, {str(self._unit)!r})"


def total(quantities, unit=None) -> Quantity:
    """The sum of ``quantities``, in ``unit`` or else in the unit of the first one.

    An empty input needs ``unit`` and gives zero in it; otherwise ``UnitError``.
    """
    from .errors import UnitError
    items = list(quantities)
    if not items:
        if unit is None:
            raise UnitError("total() of nothing needs a unit")
        return Quantity(0.0, unit)
    result = items[0] if unit is None else items[0].to(unit)
    for q in items[1:]:
        result = result + q
    return result
