Implement `scale(text, factor, mode="original")` in `recipescale.py`. It scales the ingredient
list of a recipe and optionally converts units. Keep `IngredientError` as it is. Standard library
only; do exact arithmetic with `fractions.Fraction` (never `float`).

## Arguments

`factor` is a positive `int` or `Fraction` (anything else, including `bool`, zero or negative,
raises `ValueError`). `mode` is `"original"`, `"metric"` or `"us"` (anything else raises
`ValueError`). `scale` returns a list of output lines (strings without line endings).

## Lines

`text` is split with `str.splitlines()`. For each line, whitespace runs are collapsed to one
space and the line is stripped. Empty lines produce no output. A line ending with `:` is a
section header and is output unchanged. Every other line is parsed as an ingredient below; a
line that breaks a rule raises `IngredientError` (the whole call fails).

## Ingredient grammar

Tokens are the space-separated pieces of the line.

**Numbers.** `INT` is `[0-9]+`; `DEC` is `[0-9]+\.[0-9]+`; `FRAC` is `[0-9]+/[0-9]+` (a zero
denominator is an error); `VULG` is one of `½ ⅓ ⅔ ¼ ¾ ⅛ ⅜ ⅝ ⅞`; `IV` is an `INT` immediately
followed by a `VULG` (`1½`). A *simple number* is one token of type `INT`, `DEC`, `FRAC`, `VULG`
or `IV`. A *number* is a simple number, or an `INT` token followed by a `FRAC` or `VULG` token
(a mixed number: `1 1/2`, `2 ¾`); the mixed reading always wins when possible.

**Quantity.** If the line starts with a number, it has a quantity:

- a range, written either as one token `A-B` (A and B simple numbers, e.g. `2-3`, `1/2-1`) or as
  a number, a token `-` or `to`, and a number (`1 1/2 to 2`, `2 - 3`). The upper end must be
  greater than the lower end, otherwise error;
- or the single number.

If the first token is none of these, the line has no quantity and is output as is (after the
whitespace clean-up). Every quantity value must be greater than 0 (`0`, `0/4` are errors).

**Unit.** If there is a quantity, the next token is the unit when, after removing one trailing
`.` and lower-casing, it is one of the aliases below. Otherwise there is no unit.

| unit | aliases | kind | size |
|---|---|---|---|
| tsp | tsp, teaspoon, teaspoons | volume | 5 ml |
| tbsp | tbsp, tablespoon, tablespoons | volume | 15 ml |
| cup | cup, cups, c | volume | 240 ml |
| ml | ml, milliliter, milliliters | volume | 1 ml |
| l | l, liter, liters | volume | 1000 ml |
| g | g, gram, grams | mass | 1 g |
| kg | kg, kilogram, kilograms | mass | 1000 g |
| oz | oz, ounce, ounces | mass | 28.35 g |
| lb | lb, lbs, pound, pounds | mass | 453.6 g |
| pinch | pinch, pinches | count | |
| clove | clove, cloves | count | |
| can | can, cans | count | |

**Name.** The remaining tokens joined by single spaces. If it contains a `,`, the part before the
first comma is the name and the part after it the note, each stripped. A line with a quantity
and an empty name is an error. Output: the name, plus `", " + note` when the note is non-empty.

## Scaling and conversion

Every quantity value is multiplied by `factor`. Then, by mode:

- `"original"`: the unit stays as it is.
- `"metric"`: volume units become `ml` and mass units become `g` (using the sizes above).
- `"us"`: a volume is converted, by its value in ml, to `tsp` if below 15 ml, `tbsp` if below
  60 ml, else `cup`; a mass, by its value in g, to `oz` if below 453.6 g, else `lb`.

Count units and quantities without a unit are never converted. For a range the target unit is
chosen from the upper end and both ends use it.

## Rounding and formatting

- `ml` and `g` (after any conversion): round to the nearest 0.5 if the value is below 10,
  otherwise to the nearest whole number. If the rounded value is 1000 or more and the mode is
  `"metric"`, show it in `l` / `kg` instead (rounded value / 1000).
- All other units, and quantities without a unit: round to the nearest 1/8.
- Ties round up. A positive value that rounds to 0 becomes the smallest step (1/8 or 0.5).
- Fraction-rounded values print as a whole number (`2`), a proper fraction in lowest terms
  (`3/8`) or both separated by a space (`1 1/2`). `ml`/`g` print as a whole number or with `.5`
  (`7.5`, `12`). `l`/`kg` print in decimal with no trailing zeros and no trailing `.` (`1`,
  `1.25`, `2.005`).
- A range prints as `A-B`; if both ends round to the same value it prints as one value. Whether
  a range is shown in `l`/`kg` is decided by its upper end; the lower end then uses the same
  unit (its rounded value / 1000).
- Unit names print as in the first column of the table, except that `cup`, `pinch`, `clove` and
  `can` print as `cups`, `pinches`, `cloves` and `cans` when the printed value (for a range: the
  upper end) is greater than 1.

The output line is `<quantity> <unit> <name>` or, without unit, `<quantity> <name>` (plus the
note as described above).
