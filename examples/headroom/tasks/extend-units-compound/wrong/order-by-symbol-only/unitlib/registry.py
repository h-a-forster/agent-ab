"""The table of named units that quantities can use."""

from __future__ import annotations

import math

from .dimension import (AMOUNT, CURRENT, DIMENSIONLESS, LENGTH, LUMINOSITY, MASS, TEMPERATURE,
                        TIME, Dimension)
from .errors import UnitError, UnknownUnitError
from .unit import Factor, Unit

PREFIXES = {
    "P": 1e15, "T": 1e12, "G": 1e9, "M": 1e6, "k": 1e3, "h": 1e2, "da": 1e1,
    "d": 1e-1, "c": 1e-2, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15,
}
MICRO_ALIASES = ("\u00b5", "\u03bc")


def _valid_symbol(symbol) -> bool:
    return (isinstance(symbol, str) and symbol != ""
            and all(ch == "_" or ("a" <= ch.lower() <= "z") for ch in symbol))


class Registry:
    """A set of named units, looked up by exact (case-sensitive) symbol."""

    def __init__(self):
        self._units: dict[str, Unit] = {}

    def define(self, symbol: str, scale: float, dimension: Dimension, si: bool = False,
               offset: float = 0.0) -> Unit:
        """Add a unit and return it.

        ``symbol`` must be ASCII letters and underscores only, ``scale`` a finite number
        greater than zero, and the symbol must not be defined yet; otherwise ``UnitError``.
        """
        if not _valid_symbol(symbol):
            raise UnitError(f"invalid unit symbol {symbol!r}")
        if isinstance(scale, bool) or not isinstance(scale, (int, float)):
            raise UnitError(f"scale of {symbol} must be a number")
        if not math.isfinite(scale) or scale <= 0:
            raise UnitError(f"scale of {symbol} must be finite and positive")
        if not isinstance(dimension, Dimension):
            raise UnitError(f"dimension of {symbol} must be a Dimension")
        if isinstance(offset, bool) or not isinstance(offset, (int, float)) \
                or not math.isfinite(offset):
            raise UnitError(f"offset of {symbol} must be a finite number")
        if symbol in self._units:
            raise UnitError(f"unit {symbol} is already defined")
        unit = Unit(symbol, scale, dimension, si, offset)
        self._units[symbol] = unit
        return unit

    def get(self, symbol: str) -> Unit:
        """The unit with exactly this symbol, or ``UnknownUnitError``."""
        try:
            return self._units[symbol]
        except (KeyError, TypeError):
            raise UnknownUnitError(f"unknown unit {symbol!r}") from None

    def resolve(self, symbol: str) -> Unit:
        """A defined symbol, or an SI prefix plus a defined unit with ``si=True``."""
        if symbol in self._units:
            return self._units[symbol]
        written = symbol
        for alias in MICRO_ALIASES:
            if symbol.startswith(alias):
                written = "u" + symbol[len(alias):]
                break
        for prefix in sorted(PREFIXES, key=len, reverse=True):
            if not written.startswith(prefix):
                continue
            rest = written[len(prefix):]
            base = self._units.get(rest)
            if base is not None and base.si:
                return Unit.from_factor(Factor(prefix + rest, PREFIXES[prefix] * base.scale,
                                               base.dimension, 0.0))
        raise UnknownUnitError(f"unknown unit {symbol!r}")

    def __contains__(self, symbol) -> bool:
        return symbol in self._units

    def symbols(self) -> list:
        """All defined symbols, in definition order."""
        return list(self._units)

    def __len__(self) -> int:
        return len(self._units)


def default_registry() -> Registry:
    """A new registry holding the standard units listed in the README."""
    reg = Registry()
    # SI base units. The kilogram is the coherent mass unit, but prefixes attach to the gram.
    reg.define("m", 1.0, LENGTH, si=True)
    reg.define("g", 1e-3, MASS, si=True)
    reg.define("kg", 1.0, MASS)
    reg.define("s", 1.0, TIME, si=True)
    reg.define("A", 1.0, CURRENT, si=True)
    reg.define("K", 1.0, TEMPERATURE, si=True)
    reg.define("mol", 1.0, AMOUNT, si=True)
    reg.define("cd", 1.0, LUMINOSITY, si=True)
    # Derived SI units.
    force = MASS * LENGTH / TIME ** 2
    energy = force * LENGTH
    power = energy / TIME
    reg.define("N", 1.0, force, si=True)
    reg.define("J", 1.0, energy, si=True)
    reg.define("W", 1.0, power, si=True)
    reg.define("Pa", 1.0, force / LENGTH ** 2, si=True)
    reg.define("Hz", 1.0, DIMENSIONLESS / TIME, si=True)
    reg.define("C", 1.0, CURRENT * TIME, si=True)
    reg.define("V", 1.0, power / CURRENT, si=True)
    # Accepted non-coherent units that still take prefixes.
    reg.define("L", 1e-3, LENGTH ** 3, si=True)
    reg.define("t", 1e3, MASS, si=True)
    reg.define("a", 31557600.0, TIME, si=True)  # Julian year
    # Units that never take prefixes.
    reg.define("min", 60.0, TIME)
    reg.define("h", 3600.0, TIME)
    reg.define("d", 86400.0, TIME)
    reg.define("in", 0.0254, LENGTH)
    reg.define("ft", 0.3048, LENGTH)
    reg.define("mi", 1609.344, LENGTH)
    reg.define("lb", 0.45359237, MASS)
    # Temperatures: absolute (with an offset) and differences.
    reg.define("degC", 1.0, TEMPERATURE, offset=273.15)
    reg.define("degF", 5 / 9, TEMPERATURE, offset=273.15 - 32 * 5 / 9)
    reg.define("delta_degC", 1.0, TEMPERATURE)
    reg.define("delta_degF", 5 / 9, TEMPERATURE)
    return reg


DEFAULT_REGISTRY = default_registry()
