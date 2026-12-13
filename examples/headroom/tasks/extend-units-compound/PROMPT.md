`unitlib` (read its README) only handles simple named units. Extend it with compound units,
SI prefixes, a unit parser and affine temperature units. This touches `unit.py`, `registry.py`,
`quantity.py`, `formatting.py`, `errors.py`, `__init__.py` and a new parser module. Everything
in the README that is not changed below stays true, and the existing tests must keep passing.
The package must also export `parse_unit`, `UnitParseError` and `OffsetUnitError`.

## Errors

`UnitParseError` (malformed unit text) and `OffsetUnitError` (an operation not allowed on an
absolute temperature, see below) are new subclasses of `UnitError`. `UnknownUnitError` and
`IncompatibleUnitsError` keep their meaning.

## Compound units

A `Unit` is now a product of *factors*, each a written symbol (a named unit, possibly with a
prefix, e.g. `km`, `ms`, `kg`) with a non-zero integer exponent.

1. Factors with the same written symbol merge by adding exponents; a factor whose exponent
   becomes 0 disappears. Factors with different written symbols never merge, even when they
   have the same dimension (`km*m` stays `km*m`, `m/km` stays `m/km`). A unit with no factors
   is the dimensionless unit.
2. `unit.scale` is the product of each factor's scale raised to its exponent, and
   `unit.dimension` the product of the factors' dimensions likewise. `unit.symbol` equals
   `str(unit)`.
3. `Unit * Unit`, `Unit / Unit` and `Unit ** n` (`n` an `int`; `n == 0` gives the
   dimensionless unit) return new units following rule 1.
4. Two units are equal if and only if they have the same written symbols with the same
   exponents, in any order; equal units have equal hashes. `N` and `kg*m/s^2` have the same
   dimension but are different units.

**Canonical text** (`str(unit)`): factors with a positive exponent form the numerator, those
with a negative exponent the denominator. Within each group, order factors by the absolute
value of the exponent, largest first, and break ties by symbol in plain code-point order
(`sorted()` order of the strings). A factor is written as its symbol, followed by `^n` (`n` the
absolute value of its exponent) when that is greater than 1. The numerator factors are joined
with `*`, or the numerator is `1` if there are none; then each denominator factor is appended
as `/` plus the factor. No spaces. The dimensionless unit is `1`. Examples: `kg*m/s^2`,
`W/m^2/K`, `J/K/kg`, `m^2*kg/s^2`, `1/s`.

## `parse_unit(text, registry=None)`

Returns a `Unit`, resolving symbols in `registry` (default: `DEFAULT_REGISTRY`). A non-string
is a `TypeError`.

- Leading and trailing whitespace is ignored, and so is whitespace directly around `*`, `/`
  and `^`. The rest is one or more factors separated by `*` or `/`.
- A factor is a symbol, optionally followed by `^` and an integer exponent: an optional `-`
  then one or more ASCII digits, with a value other than zero. A symbol is one or more
  characters that are letters (`str.isalpha()`) or `_`.
- Evaluation is left to right, and `/` divides by the single factor that follows it:
  `J/kg/K` is J·kg⁻¹·K⁻¹, `m/s*kg` is m·kg·s⁻¹. An exponent binds to its factor's symbol
  including the prefix: `km^2` is (km)², i.e. scale 1e6.
- The first factor may be the digit `1` without an exponent, standing for no factor:
  `parse_unit("1")` is dimensionless and `1/s` is s⁻¹. `1` anywhere else, any other number
  in place of a symbol, `1` with an exponent (`1^2`), empty text, an empty factor (`m*`, `/s`, `m**2`, `m//s`), a missing
  or zero or non-integer exponent (`m^`, `m^0`, `m^1.5`), parentheses, two symbols separated
  only by whitespace, and any other character raise `UnitParseError`.
- Well-formed text naming a symbol that cannot be resolved raises `UnknownUnitError`.

**Symbol resolution:** (1) a symbol defined in the registry is that unit, even if it also
reads as prefix + unit (`Pa` is the pascal, `ft` the foot, `min` the minute, `d` the day,
`cd` the candela). (2) Otherwise, among the prefixes below that the symbol starts with, try
the longest first; the first one whose remainder is a registry unit with `si=True` gives the
prefixed unit, whose scale is the prefix factor times the unit's scale and whose dimension is
the unit's (`dam` is the decametre, `dm` the decimetre, `mg` = 1e-6 kg, `Mg` = 1e3 kg).
Only one prefix is allowed, and units with `si=False` take none (`kkm`, `kft`, `mkg` are
unknown). (3) Otherwise `UnknownUnitError`.

Prefixes: `P` 1e15, `T` 1e12, `G` 1e9, `M` 1e6, `k` 1e3, `h` 1e2, `da` 1e1, `d` 1e-1,
`c` 1e-2, `m` 1e-3, `u` 1e-6, `n` 1e-9, `p` 1e-12, `f` 1e-15. Micro may also be written `µ`
(U+00B5) or `μ` (U+03BC); the written symbol of the factor always uses `u` (`µs` and `μs`
both parse to the unit written `us`, equal to `parse_unit("us")`).

## Quantities

- `Quantity(value, unit)` and `q.to(unit)` accept a `Unit` or a string; a string goes through
  `parse_unit` with the default registry. `to` still requires equal dimensions
  (`IncompatibleUnitsError`). Conversion is: `si = value * from.scale + from.offset`, then
  `result = (si - to.offset) / to.scale`, where `offset` is 0 for every unit except the
  absolute temperature units below.
- `q1 * q2` and `q1 / q2` multiply or divide values and units (rule 1, no conversion:
  `Quantity(2, "km") * Quantity(3, "m")` is `6.0 km*m`). A plain number times or divided by
  a quantity keeps the unit (as before); `number / q` gives the inverse unit
  (`2 / Quantity(4, "s")` is `0.5 1/s`). `q ** n` with an `int` `n` raises the value and
  the unit to `n`; any other exponent type (including `bool` and `float`) is a `TypeError`.
- `q.to_base()` returns the quantity converted to the product of the SI base units `kg`, `m`,
  `s`, `A`, `K`, `mol`, `cd` raised to the exponents of its dimension, in canonical text
  (`Quantity(1, "kJ").to_base()` is `1000.0 m^2*kg/s^2`; dimensionless gives unit `1`).
- `str(q)` is `f"{q.value} {q.unit}"` as before, except that a quantity whose unit is the
  dimensionless unit `1` (no factors) is just `str(q.value)` (e.g. `"0.5"`; but
  `Quantity(1, "m/km")` is `"1.0 m/km"`).
- `parse_quantity(text)`: everything after the whitespace that follows the number is parsed
  with `parse_unit` (so `"9.81 m / s^2"` works). Text that is only a number (after stripping)
  is now a dimensionless quantity instead of an error. `format_quantity`'s `unit` argument
  may be any unit string, and a result in the unit `1` is written as the value alone.

## Temperatures

`Registry.define` gains a keyword `offset=0.0` (finite, else `UnitError`). The default
registry adds, all with the temperature dimension and `si=False`:

| symbol | scale | offset |
|---|---|---|
| `degC` | 1 | 273.15 |
| `degF` | 5/9 | 273.15 - 32 * 5/9 |
| `delta_degC` | 1 | 0 |
| `delta_degF` | 5/9 | 0 |

A unit *has an offset* when it is a single factor (exponent 1) whose named unit was defined
with a non-zero offset (in the default registry: `degC` and `degF`); it is then an absolute
temperature. The *delta unit* of `degC` is `delta_degC` and that of `degF` is `delta_degF`.
`K` and the delta units have no offset and are ordinary units. The rules below apply to every
named unit defined with a non-zero offset, not only to `degC` and `degF` (for other offset
units, the unit of `a - b` below is your choice).

- An offset unit cannot be part of anything bigger: a unit containing such a named unit
  together with another factor, or with an exponent other than 1, raises `OffsetUnitError`,
  whether it comes from `parse_unit` (`degC/s`, `J/degC`, `degC^2`, `1/degC`) or from
  `Unit` `*`, `/`, `**`. For quantities, `*` and `/` raise `OffsetUnitError` whenever either
  operand has an offset unit, including multiplying or dividing by a plain number, and so
  does `**` with any exponent other than 1. Delta units combine freely (`J/delta_degC`).
- `a + b` and `a - b` (the dimension check comes first, as before, so `degC + m` is still
  `IncompatibleUnitsError`; then, for equal dimensions):
  - neither unit has an offset: unchanged;
  - both have an offset: `a + b` raises `OffsetUnitError`; `a - b` returns
    `a.value - b.to(a.unit).value` in the delta unit of `a`'s unit
    (`Quantity(212, "degF") - Quantity(100, "degC")` is about 0 with unit `delta_degF`);
  - only `a` has an offset: `b` is a temperature difference, so the result is in `a`'s unit
    with value `a.value ± b.value * b.unit.scale / a.unit.scale`, with no offset applied
    (`Quantity(20, "degC") + Quantity(5, "K")` is `25.0 degC`);
  - only `b` has an offset: `OffsetUnitError` for both `+` and `-`.
- Conversion, `==` and ordering use the conversion formula above, so
  `Quantity(100, "degC") == Quantity(212, "degF")` and `Quantity(-40, "degC").to("degF")` is
  -40 up to rounding. `to_base()` of an absolute temperature gives kelvin.
