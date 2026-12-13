"""Quantities: an exact value with a unit."""

from fractions import Fraction
from numbers import Rational

from .errors import DimensionError, OffsetUnitError, ParseError
from .parser import parse_number, parse_unit
from .units import Unit


def _as_fraction(value):
    if isinstance(value, bool):
        raise TypeError("booleans are not quantities")
    if isinstance(value, (int, Fraction)):
        return Fraction(value)
    if isinstance(value, float):
        return Fraction(repr(value))
    if isinstance(value, Rational):
        return Fraction(value.numerator, value.denominator)
    if isinstance(value, str):
        return parse_number(value)
    raise TypeError(f"cannot use {type(value).__name__} as a quantity value")


def _is_number(value):
    return isinstance(value, (int, Fraction, float)) and not isinstance(value, bool)


def _to_base(value, unit):
    return (value + unit.offset) * unit.scale


def _from_base(value, unit):
    return value / unit.scale - unit.offset


def convert(value, from_unit, to_unit):
    """Convert a number from one unit to another and return a Fraction."""
    src = parse_unit(from_unit)
    dst = parse_unit(to_unit)
    if str(src.dimension) != str(dst.dimension):
        raise DimensionError(f"cannot convert {src} to {dst}")
    value = _as_fraction(value)
    if src == dst:
        return value
    return _from_base(_to_base(value, src), dst)


class Quantity:
    """An exact value (a Fraction) together with a Unit."""

    __slots__ = ("_value", "_unit")
    __hash__ = None

    def __init__(self, value, unit=""):
        self._value = _as_fraction(value)
        self._unit = parse_unit(unit)

    @property
    def value(self):
        return self._value

    @property
    def unit(self):
        return self._unit

    @property
    def dimension(self):
        return self._unit.dimension

    def is_dimensionless(self):
        return self._unit.dimension.is_dimensionless()

    # -- conversion ---------------------------------------------------------

    def to(self, unit):
        unit = parse_unit(unit)
        if str(self._unit.dimension) != str(unit.dimension):
            raise DimensionError(f"cannot convert {self._unit} to {unit}")
        return Quantity(convert(self._value, self._unit, unit), unit)

    def __float__(self):
        if not self.is_dimensionless():
            raise DimensionError(f"{self._unit} is not dimensionless")
        return float(self._value * self._unit.scale)

    # -- arithmetic ---------------------------------------------------------

    def _no_offset(self, other=None):
        for q in (self, other):
            if isinstance(q, Quantity) and q._unit.is_offset:
                raise OffsetUnitError(f"arithmetic on offset unit {q._unit}")

    def _same_dimension(self, other):
        if self._unit.dimension != other._unit.dimension:
            raise DimensionError(f"{self._unit} and {other._unit} are incompatible")

    def __add__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        self._no_offset(other)
        self._same_dimension(other)
        return Quantity(self._value + convert(other._value, other._unit, self._unit), self._unit)

    def __sub__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        self._no_offset(other)
        self._same_dimension(other)
        return Quantity(self._value - convert(other._value, other._unit, self._unit), self._unit)

    def __mul__(self, other):
        if isinstance(other, Quantity):
            self._no_offset(other)
            return Quantity(self._value * other._value, self._unit * other._unit)
        if _is_number(other):
            self._no_offset()
            return Quantity(self._value * _as_fraction(other), self._unit)
        return NotImplemented

    def __rmul__(self, other):
        if _is_number(other):
            return self.__mul__(other)
        return NotImplemented

    def __truediv__(self, other):
        if isinstance(other, Quantity):
            self._no_offset(other)
            return Quantity(self._value / other._value, self._unit / other._unit)
        if _is_number(other):
            self._no_offset()
            return Quantity(self._value / _as_fraction(other), self._unit)
        return NotImplemented

    def __rtruediv__(self, other):
        if _is_number(other):
            self._no_offset()
            return Quantity(_as_fraction(other) / self._value, self._unit ** -1)
        return NotImplemented

    def __pow__(self, n):
        if not isinstance(n, int) or isinstance(n, bool):
            return NotImplemented
        self._no_offset()
        return Quantity(self._value ** n, self._unit ** n)

    def __neg__(self):
        return Quantity(-self._value, self._unit)

    def __pos__(self):
        return Quantity(self._value, self._unit)

    def __abs__(self):
        return Quantity(abs(self._value), self._unit)

    # -- comparison ---------------------------------------------------------

    def __eq__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        if self._unit.dimension != other._unit.dimension:
            return False
        return self._value == convert(other._value, other._unit, self._unit)

    def _other_value(self, other):
        self._same_dimension(other)
        return convert(other._value, other._unit, self._unit)

    def __lt__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value < self._other_value(other)

    def __le__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value <= self._other_value(other)

    def __gt__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value > self._other_value(other)

    def __ge__(self, other):
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value >= self._other_value(other)

    # -- rounding and text --------------------------------------------------

    def round(self, ndigits=0):
        from .formatting import round_half_away

        return Quantity(round_half_away(self._value, ndigits), self._unit)

    def __str__(self):
        from .formatting import format_quantity

        return format_quantity(self)

    def __format__(self, spec):
        from .formatting import format_quantity

        if spec == "":
            return format_quantity(self)
        if len(spec) >= 3 and spec[0] == "." and spec[-1] == "f" and spec[1:-1].isdigit():
            return format_quantity(self, int(spec[1:-1]))
        raise ValueError(f"unsupported format spec {spec!r}")

    def __repr__(self):
        from .formatting import decimal_text

        return f"Quantity({decimal_text(self._value)!r}, {str(self._unit)!r})"


__all__ = ["Quantity", "convert", "ParseError"]
