"""Physical dimensions as exponents over the seven SI base dimensions."""

BASES = ("L", "M", "T", "I", "K", "N", "J")


class Dimension:
    """An immutable mapping from base dimension to integer exponent."""

    __slots__ = ("_exps",)

    def __init__(self, exps=None):
        exps = dict(exps or {})
        for base in exps:
            if base not in BASES:
                raise ValueError(f"unknown base dimension {base!r}")
        self._exps = {b: int(e) for b, e in exps.items() if e}

    @classmethod
    def _raw(cls, exps):
        obj = cls.__new__(cls)
        obj._exps = exps
        return obj

    def exponent(self, base):
        return self._exps.get(base, 0)

    def __mul__(self, other):
        if not isinstance(other, Dimension):
            return NotImplemented
        out = dict(self._exps)
        for base, exp in other._exps.items():
            out[base] = out.get(base, 0) + exp
        return Dimension._raw(out)

    def __truediv__(self, other):
        if not isinstance(other, Dimension):
            return NotImplemented
        out = dict(self._exps)
        for base, exp in other._exps.items():
            out[base] = out.get(base, 0) - exp
        return Dimension._raw(out)

    def __pow__(self, n):
        if not isinstance(n, int):
            return NotImplemented
        return Dimension({b: e * n for b, e in self._exps.items()})

    def __eq__(self, other):
        if not isinstance(other, Dimension):
            return NotImplemented
        return self._exps == other._exps

    def __hash__(self):
        return hash(frozenset(self._exps.items()))

    def is_dimensionless(self):
        return not self._exps

    def __str__(self):
        parts = []
        for base in BASES:
            exp = self._exps.get(base, 0)
            if exp == 1:
                parts.append(base)
            elif exp:
                parts.append(f"{base}^{exp}")
        return "*".join(parts) or "1"

    def __repr__(self):
        return f"Dimension({str(self)!r})"


DIMENSIONLESS = Dimension()
