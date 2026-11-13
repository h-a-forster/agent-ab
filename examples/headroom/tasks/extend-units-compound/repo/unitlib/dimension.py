"""Physical dimensions as integer exponent vectors over the seven SI base dimensions."""

from __future__ import annotations

BASE_NAMES = ("length", "mass", "time", "current", "temperature", "amount", "luminosity")


class Dimension:
    """An immutable product of base dimensions with integer exponents.

    ``Dimension((1, 0, -2, 0, 0, 0, 0))`` is length / time^2 (acceleration). Dimensions are
    hashable and support ``*``, ``/`` and ``**`` with an integer exponent.
    """

    __slots__ = ("_exps",)

    def __init__(self, exponents=(0,) * len(BASE_NAMES)):
        exps = tuple(exponents)
        if len(exps) != len(BASE_NAMES):
            raise ValueError(f"a dimension needs {len(BASE_NAMES)} exponents, got {len(exps)}")
        for e in exps:
            if isinstance(e, bool) or not isinstance(e, int):
                raise TypeError("dimension exponents must be integers")
        self._exps = exps

    @classmethod
    def base(cls, name: str) -> "Dimension":
        """The dimension of one base quantity, e.g. ``Dimension.base("mass")``."""
        if name not in BASE_NAMES:
            raise ValueError(f"unknown base dimension {name!r}")
        return cls(tuple(1 if n == name else 0 for n in BASE_NAMES))

    @property
    def exponents(self) -> tuple:
        return self._exps

    @property
    def is_dimensionless(self) -> bool:
        return not any(self._exps)

    def __mul__(self, other: "Dimension") -> "Dimension":
        if not isinstance(other, Dimension):
            return NotImplemented
        return Dimension(a + b for a, b in zip(self._exps, other._exps))

    def __truediv__(self, other: "Dimension") -> "Dimension":
        if not isinstance(other, Dimension):
            return NotImplemented
        return Dimension(a - b for a, b in zip(self._exps, other._exps))

    def __pow__(self, n: int) -> "Dimension":
        if isinstance(n, bool) or not isinstance(n, int):
            return NotImplemented
        return Dimension(a * n for a in self._exps)

    def __eq__(self, other) -> bool:
        if not isinstance(other, Dimension):
            return NotImplemented
        return self._exps == other._exps

    def __hash__(self) -> int:
        return hash(self._exps)

    def __str__(self) -> str:
        if self.is_dimensionless:
            return "dimensionless"
        num = [_power(n, e) for n, e in zip(BASE_NAMES, self._exps) if e > 0]
        den = [_power(n, -e) for n, e in zip(BASE_NAMES, self._exps) if e < 0]
        text = "*".join(num) if num else "1"
        for part in den:
            text += "/" + part
        return text

    def __repr__(self) -> str:
        return f"Dimension({self._exps!r})"


def _power(name: str, exp: int) -> str:
    return name if exp == 1 else f"{name}^{exp}"


DIMENSIONLESS = Dimension()
LENGTH = Dimension.base("length")
MASS = Dimension.base("mass")
TIME = Dimension.base("time")
CURRENT = Dimension.base("current")
TEMPERATURE = Dimension.base("temperature")
AMOUNT = Dimension.base("amount")
LUMINOSITY = Dimension.base("luminosity")
