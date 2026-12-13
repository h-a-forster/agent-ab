"""Quantities: a float value together with a unit."""

from __future__ import annotations

import math

from .dimension import Dimension
from .errors import IncompatibleUnitsError, UnitError
from .registry import DEFAULT_REGISTRY
from .unit import Unit

_REL_TOL = 1e-9


def _check_number(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"a quantity value must be an int or float, not {type(value).__name__}")
    return float(value)


def _as_unit(unit) -> Unit:
    if isinstance(unit, Unit):
        return unit
    if isinstance(unit, str):
        return DEFAULT_REGISTRY.get(unit)
    raise TypeError(f"expected a Unit or a unit symbol, not {type(unit).__name__}")


class Quantity:
    """An immutable value with a unit, e.g. ``Quantity(3, "km")``.

    ``unit`` is a ``Unit`` or a symbol looked up in the default registry. The value is
    stored as a float. Quantities are not hashable (equality is approximate).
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

    def to(self, unit) -> "Quantity":
        """This quantity expressed in ``unit`` (a ``Unit`` or a symbol)."""
        target = _as_unit(unit)
        return Quantity(self._value * self._unit.conversion_factor(target), target)

    def _same_dimension(self, other: "Quantity", op: str) -> "Quantity":
        if self.dimension != other.dimension:
            raise IncompatibleUnitsError(
                f"cannot {op} {other.unit} ({other.dimension}) and {self._unit} ({self.dimension})")
        return other.to(self._unit)

    # Addition and subtraction: same dimension only; the result uses the left unit.
    def __add__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        return Quantity(self._value + self._same_dimension(other, "add").value, self._unit)

    def __sub__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        return Quantity(self._value - self._same_dimension(other, "subtract").value, self._unit)

    # Multiplication and division by plain numbers keep the unit.
    def __mul__(self, other):
        if isinstance(other, Quantity):
            raise UnitError("products of quantities are not supported yet")
        if isinstance(other, bool) or not isinstance(other, (int, float)):
            return NotImplemented
        return Quantity(self._value * other, self._unit)

    __rmul__ = __mul__

    def __truediv__(self, other):
        if isinstance(other, Quantity):
            raise UnitError("quotients of quantities are not supported yet")
        if isinstance(other, bool) or not isinstance(other, (int, float)):
            return NotImplemented
        return Quantity(self._value / other, self._unit)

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
        return f"{self._value} {self._unit}"

    def __repr__(self) -> str:
        return f"Quantity({self._value!r}, {str(self._unit)!r})"


def total(quantities, unit=None) -> Quantity:
    """The sum of ``quantities``, in ``unit`` or else in the unit of the first one.

    An empty input needs ``unit`` and gives zero in it; otherwise ``UnitError``.
    """
    items = list(quantities)
    if not items:
        if unit is None:
            raise UnitError("total() of nothing needs a unit")
        return Quantity(0.0, unit)
    result = items[0] if unit is None else items[0].to(unit)
    for q in items[1:]:
        result = result + q
    return result
