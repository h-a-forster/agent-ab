Implement `scale(text, factor, system)` in `recipe.py` (a stub now): it scales the ingredient
lines of a recipe and converts them to one measurement system with kitchen-friendly rounding.
Follow the specification exactly; everything in it is checked. Use exact rational arithmetic
(`fractions.Fraction`); standard library only.

## Interface

```python
class RecipeError(ValueError): ...

def scale(text: str, factor: str, system: str) -> str: ...
```

`system` is `"metric"` or `"us"`; anything else is a `RecipeError`. `factor` is a **single
quantity token** (below) whose value must be greater than 0; otherwise `RecipeError`.

## Lines

`text` is split into lines on `\n`; a trailing `\r` is removed from each line. The output is
the processed lines joined with `\n` (same number of lines). Each line is split into tokens on
runs of whitespace.

A line is an **ingredient line** when its first token is a quantity: either a whole number
token followed by a fraction token (a **mixed number**, `1 1/2`, value whole + fraction), or a
single quantity token. Quantity tokens: a whole number `[0-9]+`; a decimal `[0-9]+\.[0-9]+`; a
fraction `[0-9]+/[0-9]+` (a zero denominator is a `RecipeError`). Every other line (headings,
"salt to taste", blank lines) is output unchanged (apart from the removed `\r`).

After the quantity comes an optional **unit**: the next token, if it is one of the aliases
below (compared case-insensitively). The remaining tokens are the **name**, joined with single
spaces; an ingredient line without a name is a `RecipeError`. A line without a unit is a
**count** line (`3 eggs`).

| unit | aliases | kind | base amount |
|---|---|---|---|
| tsp | `tsp` `teaspoon` `teaspoons` | volume | 5 ml |
| tbsp | `tbsp` `tablespoon` `tablespoons` | volume | 15 ml |
| cup | `cup` `cups` | volume | 240 ml |
| ml | `ml` `milliliter` `milliliters` | volume | 1 ml |
| l | `l` `liter` `liters` `litre` `litres` | volume | 1000 ml |
| g | `g` `gram` `grams` | mass | 1 g |
| kg | `kg` `kilogram` `kilograms` | mass | 1000 g |
| oz | `oz` `ounce` `ounces` | mass | 28 g |
| lb | `lb` `lbs` `pound` `pounds` | mass | 448 g |
| pinch | `pinch` `pinches` | pinch | - |

The output line is `<quantity> <unit> <name>` (or `<quantity> <name>` for count lines), single
spaces, with the unit written in the short form of the first column.

## Scaling and conversion

The scaled amount is quantity x factor, exact. **Rounding** a value `x > 0` to a step `s` gives
the nearest multiple of `s`, exact halves rounding up; if that is 0, the result is `s` instead.

- **Count** lines: the scaled amount rounded **up** to a whole number (ceiling).
- **Pinch** lines: rounded to step 1 (so never below 1); unit stays `pinch`.
- **Volume** and **mass** lines are converted to the base amount (ml or g) and then to the
  target system. The output unit is chosen from the **unrounded** base amount, then the value
  in that unit is rounded:

| system | kind | base amount | unit | step |
|---|---|---|---|---|
| metric | volume | `>= 1000` ml | l | 1/100 |
| metric | volume | `>= 100` ml | ml | 5 |
| metric | volume | `< 100` ml | ml | 1 |
| metric | mass | `>= 1000` g | kg | 1/100 |
| metric | mass | `>= 100` g | g | 5 |
| metric | mass | `>= 10` g | g | 1 |
| metric | mass | `< 10` g | g | 1/2 |
| us | volume | `>= 60` ml | cup | 1/8 |
| us | volume | `>= 15` ml | tbsp | 1/2 |
| us | volume | `< 15` ml | tsp | 1/8 |
| us | mass | `>= 448` g | lb | 1/4 |
| us | mass | `< 448` g | oz | 1/4 |

## Number formatting

- metric: a whole value is written as an integer (`500`); otherwise as a decimal with no
  trailing zeros (`7.5`, `1.25`, `0.06`).
- us: lowest-terms fractions: a whole value as an integer (`2`), a value below 1 as `n/d`
  (`3/4`), otherwise as a mixed number `w n/d` (`1 1/2`).
- count and pinch quantities are integers.

Example: `scale("Dough\n1 1/2 cups flour\n2 eggs", "2", "metric")` is
`"Dough\n720 ml flour\n4 eggs"`.
