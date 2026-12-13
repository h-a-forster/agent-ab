# unitlib

Physical quantities with units: conversion, comparison and arithmetic on simple named units.

```python
from unitlib import Quantity, parse_quantity, format_quantity

d = Quantity(3000, "m")
d.to("ft")                         # Quantity(9842.51..., 'ft')
Quantity(1, "mi") + Quantity(1, "ft")   # result in miles
parse_quantity("2.5 h").to("min")  # 150 min
format_quantity(Quantity(1, "in"), digits=2, unit="m")   # '0.03 m'
```

## Modules

* `dimension.py`  `Dimension`, an exponent vector over the seven SI base dimensions
  (`BASE_NAMES` order: length, mass, time, current, temperature, amount, luminosity)
* `unit.py`       `Unit`: symbol, `scale` (size in the coherent SI unit), dimension, `si` flag
* `registry.py`   `Registry` of named units and `DEFAULT_REGISTRY`, the standard table below
* `quantity.py`   `Quantity` and `total()`
* `formatting.py` `format_quantity()` and `parse_quantity()`
* `errors.py`     `UnitError` (a `ValueError`), `UnknownUnitError`, `IncompatibleUnitsError`

## Standard units (`default_registry()`)

| symbol | meaning | scale | `si` |
|---|---|---|---|
| m, s, A, K, mol, cd | SI base units | 1 | yes |
| g | gram | 1e-3 kg | yes |
| kg | kilogram (coherent mass unit) | 1 | no |
| N, J, W, Pa, Hz, C, V | derived SI units | 1 | yes |
| L | litre | 1e-3 m^3 | yes |
| t | tonne | 1e3 kg | yes |
| a | Julian year | 31557600 s | yes |
| min, h, d | minute, hour, day | 60, 3600, 86400 s | no |
| in, ft, mi | inch, foot, mile | 0.0254, 0.3048, 1609.344 m | no |
| lb | pound | 0.45359237 kg | no |

Symbols are case-sensitive and consist of ASCII letters and underscores.

## Invariants

1. Quantities and units are immutable; every operation returns a new object.
2. A quantity's value is stored as a `float`; `bool` and non-numbers are a `TypeError`.
3. Conversion multiplies by `from.scale / to.scale`; it needs equal dimensions, otherwise
   `IncompatibleUnitsError`.
4. `a + b` and `a - b` need equal dimensions (`IncompatibleUnitsError` otherwise) and give the
   result in `a`'s unit. Adding a plain number to a quantity is a `TypeError`.
5. `==` converts the right operand into the left unit and compares with a relative tolerance
   of 1e-9; quantities of different dimensions are unequal. `<`, `<=`, `>`, `>=` raise
   `IncompatibleUnitsError` across dimensions. Quantities are unhashable.
6. Multiplying or dividing by a plain number keeps the unit.
7. `str(q)` is `f"{q.value} {q.unit}"` (e.g. `"2.5 km"`).

Run the tests with `python -m unittest discover -s tests -t .`.
