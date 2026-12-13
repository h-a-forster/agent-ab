"""The unit table and SI prefixes, and symbol lookup."""

from dataclasses import dataclass
from fractions import Fraction

from .dimensions import Dimension
from .errors import ParseError


@dataclass(frozen=True)
class UnitDef:
    symbol: str
    scale: Fraction
    dimension: Dimension
    offset: Fraction = Fraction(0)
    prefixable: bool = True


def _d(**exps):
    return Dimension(exps)


_TABLE = [
    UnitDef("m", Fraction(1), _d(L=1)),
    UnitDef("g", Fraction(1, 1000), _d(M=1)),
    UnitDef("s", Fraction(1), _d(T=1)),
    UnitDef("A", Fraction(1), _d(I=1)),
    UnitDef("K", Fraction(1), _d(K=1)),
    UnitDef("mol", Fraction(1), _d(N=1)),
    UnitDef("cd", Fraction(1), _d(J=1)),
    UnitDef("N", Fraction(1), _d(M=1, L=1, T=-2)),
    UnitDef("J", Fraction(1), _d(M=1, L=2, T=-2)),
    UnitDef("W", Fraction(1), _d(M=1, L=2, T=-3)),
    UnitDef("Pa", Fraction(1), _d(M=1, L=-1, T=-2)),
    UnitDef("Hz", Fraction(1), _d(T=-1)),
    UnitDef("C", Fraction(1), _d(I=1, T=1)),
    UnitDef("V", Fraction(1), _d(M=1, L=2, T=-3, I=-1)),
    UnitDef("L", Fraction(1, 1000), _d(L=3)),
    UnitDef("t", Fraction(1000), _d(M=1)),
    UnitDef("a", Fraction(31557600), _d(T=1)),
    UnitDef("min", Fraction(60), _d(T=1), prefixable=False),
    UnitDef("h", Fraction(3600), _d(T=1), prefixable=False),
    UnitDef("d", Fraction(86400), _d(T=1), prefixable=False),
    UnitDef("in", Fraction("0.0254"), _d(L=1), prefixable=False),
    UnitDef("ft", Fraction("0.3048"), _d(L=1), prefixable=False),
    UnitDef("mi", Fraction("1609.344"), _d(L=1), prefixable=False),
    UnitDef("lb", Fraction("0.45359237"), _d(M=1), prefixable=False),
    UnitDef("degC", Fraction(1), _d(K=1), offset=Fraction("273.15"), prefixable=False),
    UnitDef("degF", Fraction(5, 9), _d(K=1), offset=Fraction("459.67"), prefixable=False),
]

UNITS = {u.symbol: u for u in _TABLE}

PREFIXES = {
    "Y": Fraction(10) ** 24, "Z": Fraction(10) ** 21, "E": Fraction(10) ** 18,
    "P": Fraction(10) ** 15, "T": Fraction(10) ** 12, "G": Fraction(10) ** 9,
    "M": Fraction(10) ** 6, "k": Fraction(10) ** 3, "h": Fraction(10) ** 2,
    "da": Fraction(10), "d": Fraction(1, 10), "c": Fraction(1, 100),
    "m": Fraction(1, 1000), "u": Fraction(1, 10 ** 6), "µ": Fraction(1, 10 ** 6),
    "n": Fraction(1, 10 ** 9), "p": Fraction(1, 10 ** 12), "f": Fraction(1, 10 ** 15),
    "a": Fraction(1, 10 ** 18),
}

# Longest prefixes first so that "da" wins over "d".
_PREFIX_ORDER = sorted(PREFIXES, key=len, reverse=True)

_cache = {}


def lookup(symbol):
    """Resolve a unit symbol to ``(prefix_factor, UnitDef)``.

    Raises ParseError for unknown symbols.
    """
    if symbol in _cache:
        return _cache[symbol]
    result = None
    if symbol in UNITS:
        result = (Fraction(1), UNITS[symbol])
    for prefix in _PREFIX_ORDER:
        if result is not None:
            break
        if symbol.startswith(prefix) and len(symbol) > len(prefix):
            base = UNITS.get(symbol[len(prefix):])
            if base is not None and base.prefixable:
                result = (PREFIXES[prefix], base)
                break
    if result is None:
        raise ParseError(f"unknown unit {symbol!r}")
    _cache[symbol] = result
    return result
