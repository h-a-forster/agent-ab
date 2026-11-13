# unitqty

Exact physical quantities: parse `"3.5 km/h"`, convert between units, check dimensions, do
arithmetic and format the result. Values are `fractions.Fraction`, so nothing is lost to
binary floating point.

```python
from unitqty import Quantity, parse_quantity, format_quantity

speed = parse_quantity("90 km/h")
speed.to("m/s")                         # Quantity('25', 'm/s')
format_quantity(speed.to("m/s"), 1)     # '25.0 m/s'
```

Run the tests with `python -m unittest discover -s tests -t .`.

## Units

Every unit symbol has a scale to SI base units and a dimension over the seven base dimensions
`L` (length), `M` (mass), `T` (time), `I` (current), `K` (temperature), `N` (amount),
`J` (luminous intensity).

| Symbol | Meaning | Scale (SI) | Dimension | Prefixable |
|---|---|---|---|---|
| `m` | metre | 1 | L | yes |
| `g` | gram | 1/1000 | M | yes |
| `s` | second | 1 | T | yes |
| `A` | ampere | 1 | I | yes |
| `K` | kelvin | 1 | K | yes |
| `mol` | mole | 1 | N | yes |
| `cd` | candela | 1 | J | yes |
| `N` | newton | 1 | M L T^-2 | yes |
| `J` | joule | 1 | M L^2 T^-2 | yes |
| `W` | watt | 1 | M L^2 T^-3 | yes |
| `Pa` | pascal | 1 | M L^-1 T^-2 | yes |
| `Hz` | hertz | 1 | T^-1 | yes |
| `C` | coulomb | 1 | I T | yes |
| `V` | volt | 1 | M L^2 T^-3 I^-1 | yes |
| `L` | litre | 1/1000 | L^3 | yes |
| `t` | tonne | 1000 | M | yes |
| `a` | year (annum, 365.25 d) | 31557600 | T | yes |
| `min` | minute | 60 | T | no |
| `h` | hour | 3600 | T | no |
| `d` | day | 86400 | T | no |
| `in` | inch | 0.0254 | L | no |
| `ft` | foot | 0.3048 | L | no |
| `mi` | mile | 1609.344 | L | no |
| `lb` | pound | 0.45359237 | M | no |
| `degC` | degree Celsius | 1, offset 273.15 | K | no |
| `degF` | degree Fahrenheit | 5/9, offset 459.67 | K | no |

SI prefixes: `Y` 10^24, `Z` 10^21, `E` 10^18, `P` 10^15, `T` 10^12, `G` 10^9, `M` 10^6,
`k` 10^3, `h` 10^2, `da` 10^1, `d` 10^-1, `c` 10^-2, `m` 10^-3, `u` and `µ` 10^-6, `n` 10^-9,
`p` 10^-12, `f` 10^-15, `a` 10^-18.

**Symbol lookup.** A symbol that is exactly a unit in the table always means that unit, even
when it could also be read as prefix + unit (`ft` is the foot, never a femto-tonne; `Pa` is the
pascal, never a peta-year). Otherwise the symbol must be exactly one prefix followed by a
prefixable unit (`km`, `dam`, `µs`, `us`, `kPa`, `mL`, `Ma`); longer prefixes are tried first,
so `dam` is the decametre. Anything else is a `ParseError`.

**Unit expressions** (`parse_unit`): factors separated by `*`, `·` or `/`, read left to right;
`/` divides by the next factor only (`kg/m/s` is kg·m⁻¹·s⁻¹ and `m/s*kg` is m·kg·s⁻¹). A factor
is a symbol with an optional exponent `^n` (a non-zero integer, may be negative). Spaces around
operators are allowed. The first factor may be `1` (as in `1/s`). An empty expression (or `1`)
is the dimensionless unit. A prefix belongs to its factor and is raised to the factor's
exponent: `km^2` is (1000 m)² = 10^6 m², `m/ms` is 1000 s⁻¹ · m, `cm^3` is 10^-6 m³.

**Combining units.** A unit is a set of `(symbol, exponent)` terms, `symbol` including its
prefix. Multiplying or dividing units adds or subtracts the exponents of identical symbols and
drops terms whose exponent becomes 0, so `m/s * s` is `m`; different symbols are never merged,
even with the same dimension (`km * m` stays `km*m`). Two units are equal when they have the
same terms, in any order.

**Dimensions.** `Unit.dimension` is a `Dimension`; dimensions are equal when every base
exponent is equal (a base with exponent 0 is the same as an absent base), and a dimension with
all exponents 0 is dimensionless. So `km*min/h` has dimension L, and `m/ft` and `J/N/m` are
dimensionless. `Dimension(exps)` takes a dict of base to exponent (`Dimension({"L": 1, "T": -1})`);
dimensions support `*`, `/`, `** int`, `==`, `hash` (consistent with `==`) and
`is_dimensionless()`.

**Formatting units** (`str(unit)`): terms with positive exponents in order of first appearance
joined by `*`, then for each negative-exponent term `/symbol` (with `^n` when the remaining
exponent `n` is not 1). With no positive terms the numerator is `1`. The dimensionless unit is
the empty string. Examples: `km*min/h`, `kg/m/s^2`, `1/s`, `m^2`.

## Quantities

`Quantity(value, unit="")`: `value` is an `int`, a `Fraction`, a decimal string like `"2.5"` or
`"-1e3"` (read exactly), or a `float` (read as `Fraction(repr(value))`); `unit` is a `Unit` or a
unit expression. `.value` is a `Fraction`, `.unit` a `Unit`, `.dimension` the unit's dimension.

`parse_quantity(text)`: optional whitespace, a number (`[+-]digits[.digits][e[+-]digits]`, or
`.5`), optional whitespace, a unit expression (possibly empty), optional whitespace.

**Conversion** (`q.to(unit)`, `convert(value, from_unit, to_unit)` returning a `Fraction`):
the units must have equal dimensions, else `DimensionError`. A value `v` in unit `u` is
`(v + offset(u)) * scale(u)` in SI base units, and an SI value `b` is `b / scale(u) - offset(u)`
in `u`. `offset(u)` is the offset of `degC`/`degF` when `u` is exactly that one symbol with
exponent 1, and 0 for every other unit; inside compound units or powers (`degF/min`, `degC^2`)
temperature units are differences and only their scale applies. So 100 degC is 212 degF,
0 K is -459.67 degF, and 9 degF/min is 5 degC/min.

**Arithmetic.**
* `a + b`, `a - b`: both `Quantity` with equal dimensions (else `DimensionError`); `b` is
  converted to `a`'s unit and the result is in `a`'s unit.
* `a * b`, `a / b` with quantities multiply/divide values and units (see Combining units);
  with an `int`/`Fraction`/`float` only the value changes; `number / q` gives the reciprocal
  unit. `q ** n` (integer `n`) raises value and unit to `n`. `-q`, `+q`, `abs(q)` keep the unit.
* A quantity whose unit is exactly `degC` or `degF` (exponent 1) cannot be added, subtracted,
  multiplied, divided or raised to a power: `OffsetUnitError`. Convert to `K` first.
* `a == b` is `False` for different dimensions, otherwise compares `a`'s value with `b`
  converted to `a`'s unit. `<`, `<=`, `>`, `>=` do the same but raise `DimensionError` for
  different dimensions. Quantities are not hashable.
* `q.is_dimensionless()`; `float(q)` gives the value in SI scale (`float(Quantity(1, "m/ft"))`
  is about 3.28) and raises `DimensionError` unless `q` is dimensionless.

**Rounding and formatting.** All rounding rounds half away from zero, on the exact value:
`2.345` to 2 decimals is `2.35`, `-2.5` to 0 decimals is `-3`, `0.125` to 2 decimals is `0.13`.
* `q.round(ndigits=0)` returns a `Quantity` in the same unit with the rounded value.
* `format_quantity(q, digits=None, unit=None)`: converts to `unit` first if given. With
  `digits` an int ≥ 0, prints exactly that many decimals. With `digits=None`, prints the exact
  value when it is a terminating decimal (shortest form: `2.5`, `1000`, `0.001`), otherwise the
  value rounded to 9 decimals with trailing zeros (and a trailing `.`) removed. Never uses
  exponent notation, never prints `-0` (a result that rounds to zero has no minus sign). The
  unit follows after one space; a dimensionless quantity prints the number alone.
* `str(q)` is `format_quantity(q)`; `format(q, ".3f")` is `format_quantity(q, 3)` and
  `format(q, "")` is `str(q)`; any other format spec raises `ValueError`.

## Errors

`UnitError` (a `ValueError`) is the base. `ParseError`: malformed text or unknown symbol.
`DimensionError`: incompatible dimensions. `OffsetUnitError`: arithmetic on `degC`/`degF`.
