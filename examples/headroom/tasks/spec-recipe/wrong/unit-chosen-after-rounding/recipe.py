"""Recipe scaling and unit conversion. See the task description for the specification."""
from __future__ import annotations

import math
import re
from fractions import Fraction


class RecipeError(ValueError):
    """Invalid recipe line, factor or system."""


_WHOLE = re.compile(r"[0-9]+\Z")
_DEC = re.compile(r"[0-9]+\.[0-9]+\Z")
_FRAC = re.compile(r"([0-9]+)/([0-9]+)\Z")

UNITS = {}
for short, aliases, kind, base in [
    ("tsp", "tsp teaspoon teaspoons", "volume", 5), ("tbsp", "tbsp tablespoon tablespoons", "volume", 15),
    ("cup", "cup cups", "volume", 240), ("ml", "ml milliliter milliliters", "volume", 1),
    ("l", "l liter liters litre litres", "volume", 1000), ("g", "g gram grams", "mass", 1),
    ("kg", "kg kilogram kilograms", "mass", 1000), ("oz", "oz ounce ounces", "mass", 28),
    ("lb", "lb lbs pound pounds", "mass", 448), ("pinch", "pinch pinches", "pinch", None),
]:
    for a in aliases.split():
        UNITS[a] = (short, kind, base)

TABLE = {
    ("metric", "volume"): [(1000, "l", Fraction(1, 100), 1000), (100, "ml", 5, 1), (0, "ml", 1, 1)],
    ("metric", "mass"): [(1000, "kg", Fraction(1, 100), 1000), (100, "g", 5, 1), (10, "g", 1, 1),
                         (0, "g", Fraction(1, 2), 1)],
    ("us", "volume"): [(60, "cup", Fraction(1, 8), 240), (15, "tbsp", Fraction(1, 2), 15),
                       (0, "tsp", Fraction(1, 8), 5)],
    ("us", "mass"): [(448, "lb", Fraction(1, 4), 448), (0, "oz", Fraction(1, 4), 28)],
}


def _token(tok):
    if _WHOLE.match(tok):
        return Fraction(int(tok))
    if _DEC.match(tok):
        return Fraction(tok)
    m = _FRAC.match(tok)
    if m:
        if int(m.group(2)) == 0:
            raise RecipeError("zero denominator")
        return Fraction(int(m.group(1)), int(m.group(2)))
    return None


def _round(x, step):
    step = Fraction(step)
    r = math.floor(x / step + Fraction(1, 2)) * step
    return r if r != 0 else step


def _metric(v):
    if v.denominator == 1:
        return str(v.numerator)
    n = int(v * 100)  # every metric step is a multiple of 1/100
    return f"{n // 100}.{n % 100:02d}".rstrip("0").rstrip(".")


def _us(v):
    w, rest = divmod(v, 1)
    if rest == 0:
        return str(w)
    frac = f"{rest.numerator}/{rest.denominator}"
    return frac if w == 0 else f"{w} {frac}"


def scale(text: str, factor: str, system: str) -> str:
    if system not in ("metric", "us"):
        raise RecipeError("bad system")
    f = _token(factor) if isinstance(factor, str) else None
    if f is None or f <= 0:
        raise RecipeError("bad factor")
    out = []
    for line in text.split("\n"):
        if line.endswith("\r"):
            line = line[:-1]
        tok = line.split()
        q = _token(tok[0]) if tok else None
        if q is None:
            out.append(line)
            continue
        i = 1
        if _WHOLE.match(tok[0]) and len(tok) > 1 and _FRAC.match(tok[1]):
            q += _token(tok[1])
            i = 2
        unit = UNITS.get(tok[i].lower()) if i < len(tok) else None
        if unit:
            i += 1
        name = " ".join(tok[i:])
        if not name:
            raise RecipeError("missing name")
        amount = q * f
        if unit is None:
            out.append(f"{math.ceil(amount)} {name}")
            continue
        short, kind, base = unit
        if kind == "pinch":
            out.append(f"{_round(amount, 1)} pinch {name}")
            continue
        b = amount * base
        for lo, u, step, size in TABLE[(system, kind)]:
            if _round(b / size, step) * size >= lo:
                v = _round(b / size, step)
                num = _metric(v) if system == "metric" else _us(v)
                out.append(f"{num} {u} {name}")
                break
    return "\n".join(out)
