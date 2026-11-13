"""Scale a recipe's ingredient list and convert units."""
from __future__ import annotations

import math
import re
from fractions import Fraction


class IngredientError(ValueError):
    pass


VULGAR = {"½": Fraction(1, 2), "⅓": Fraction(1, 3), "⅔": Fraction(2, 3), "¼": Fraction(1, 4),
          "¾": Fraction(3, 4), "⅛": Fraction(1, 8), "⅜": Fraction(3, 8), "⅝": Fraction(5, 8),
          "⅞": Fraction(7, 8)}
V = "[" + "".join(VULGAR) + "]"
INT_RE = re.compile(r"[0-9]+")
FRAC_RE = re.compile(r"([0-9]+)/([0-9]+)")
SIMPLE_RE = re.compile(rf"[0-9]+\.[0-9]+|[0-9]+/[0-9]+|[0-9]+{V}|[0-9]+|{V}")

UNITS = {}
for _name, _aliases, _kind, _size in [
    ("tsp", "tsp teaspoon teaspoons", "volume", Fraction(5)),
    ("tbsp", "tbsp tablespoon tablespoons", "volume", Fraction(15)),
    ("cup", "cup cups c", "volume", Fraction(240)),
    ("ml", "ml milliliter milliliters", "volume", Fraction(1)),
    ("l", "l liter liters", "volume", Fraction(1000)),
    ("g", "g gram grams", "mass", Fraction(1)),
    ("kg", "kg kilogram kilograms", "mass", Fraction(1000)),
    ("oz", "oz ounce ounces", "mass", Fraction("28.35")),
    ("lb", "lb lbs pound pounds", "mass", Fraction("453.6")),
    ("pinch", "pinch pinches", "count", None),
    ("clove", "clove cloves", "count", None),
    ("can", "can cans", "count", None),
]:
    for _a in _aliases.split():
        UNITS[_a] = (_name, _kind, _size)
SIZES = {name: size for name, _kind, size in UNITS.values()}
PLURAL = {"cup": "cups", "pinch": "pinches", "clove": "cloves", "can": "cans"}


def _simple(tok):
    if not SIMPLE_RE.fullmatch(tok):
        return None
    if tok[-1] in VULGAR:
        return (Fraction(int(tok[:-1])) if len(tok) > 1 else 0) + VULGAR[tok[-1]]
    m = FRAC_RE.fullmatch(tok)
    if m:
        if int(m[2]) == 0:
            raise IngredientError(f"zero denominator in {tok!r}")
        return Fraction(int(m[1]), int(m[2]))
    return Fraction(tok)


def _number(tokens, i):
    """Parse a number at tokens[i]; return (value, next index) or None."""
    if i >= len(tokens):
        return None
    tok = tokens[i]
    if INT_RE.fullmatch(tok) and i + 1 < len(tokens):
        nxt = tokens[i + 1]
        if FRAC_RE.fullmatch(nxt) or nxt in VULGAR:
            return Fraction(int(tok)) + _simple(nxt), i + 2
    value = _simple(tok)
    if value is None:
        return None
    return value, i + 1


def _quantity(tokens):
    """Return ((low, high, is_range) or None, index after the quantity)."""
    first = tokens[0]
    if first.count("-") == 1:
        a, b = first.split("-")
        lo, hi = _simple(a) if a else None, _simple(b) if b else None
        if lo is not None and hi is not None:
            return (lo, hi, True), 1
    num = _number(tokens, 0)
    if num is None:
        return None, 0
    value, i = num
    if i < len(tokens) and tokens[i] in ("-", "to"):
        upper = _number(tokens, i + 1)
        if upper is not None:
            return (value, upper[0], True), upper[1]
    return (value, value, False), i


def _round(x, step):
    r = math.floor(x / step + Fraction(1, 2)) * step
    return step if r == 0 and x > 0 else r


def _fmt_fraction(x):
    whole, rest = divmod(x, 1)
    if rest == 0:
        return str(whole)
    frac = f"{rest.numerator}/{rest.denominator}"
    return f"{whole} {frac}" if whole else frac


def _fmt_decimal(x):
    if x.denominator == 1:
        return str(x.numerator)
    whole, rest = divmod(x, 1)
    digits = ""
    for _ in range(4):
        rest *= 10
        d, rest = divmod(rest, 1)
        digits += str(d)
        if rest == 0:
            break
    return f"{whole}.{digits.rstrip('0')}"


def _render(value, unit, mode):
    """Round and format one value already in `unit`. Return (text, printed value, unit)."""
    if unit in ("ml", "g"):
        r = _round(value, Fraction(1, 2) if value < 10 else Fraction(1))
        if r >= 1000 and mode == "metric":
            big = r / 1000
            return _fmt_decimal(big), big, "l" if unit == "ml" else "kg"
        return _fmt_decimal(r), r, unit
    r = _round(value, Fraction(1, 8))
    return _fmt_fraction(r), r, unit


def _target(value, unit, kind, mode):
    """Return the target unit for a value in `unit`."""
    if kind == "count" or unit is None or mode == "original":
        return unit
    base = value * SIZES[unit]
    if mode == "metric":
        return "ml" if kind == "volume" else "g"
    if kind == "volume":
        return "tsp" if base < 15 else "tbsp" if base < 60 else "cup"
    return "oz" if base < Fraction("453.6") else "lb"


def _ingredient(line, factor, mode):
    tokens = line.split(" ")
    qty, i = _quantity(tokens)
    if qty is None:
        return line
    lo, hi, is_range = qty
    if lo <= 0 or hi <= 0:
        raise IngredientError("quantity must be positive")
    if is_range and hi <= lo:
        raise IngredientError("bad range")
    unit = kind = None
    if i < len(tokens):
        key = tokens[i][:-1] if tokens[i].endswith(".") else tokens[i]
        if key.lower() in UNITS:
            unit, kind, _size = UNITS[key.lower()]
            i += 1
    rest = " ".join(tokens[i:])
    name, comma, note = rest.partition(",")
    name, note = name.strip(), note.strip()
    if not name:
        raise IngredientError("missing name")
    lo, hi = lo * factor, hi * factor
    target = _target(lo, unit, kind, mode)
    if target != unit:
        lo, hi = lo * SIZES[unit] / SIZES[target], hi * SIZES[unit] / SIZES[target]
    hi_text, hi_val, shown = _render(hi, target, mode)
    if is_range:
        lo_text, lo_val, lo_unit = _render(lo, target, mode)
        if lo_unit != shown:
            lo_text = _fmt_decimal(lo_val / 1000)  # lower end follows the upper end into l/kg
        qty_text = hi_text if lo_text == hi_text else f"{lo_text}-{hi_text}"
    else:
        qty_text = hi_text
    parts = [qty_text]
    if shown is not None:
        parts.append(PLURAL[shown] if shown in PLURAL and hi_val > 1 else shown)
    parts.append(name + (", " + note if note else ""))
    return " ".join(parts)


def scale(text, factor, mode="original"):
    if isinstance(factor, bool) or not isinstance(factor, (int, Fraction)) or factor <= 0:
        raise ValueError("factor must be a positive int or Fraction")
    if mode not in ("original", "metric", "us"):
        raise ValueError(f"unknown mode {mode!r}")
    out = []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        if line.endswith(":"):
            out.append(line)
            continue
        out.append(_ingredient(line, Fraction(factor), mode))
    return out
