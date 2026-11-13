Implement `reconcile(journal, counts, catalogue, as_of)` in `stocktake.py`. It replays a
warehouse movement journal lot by lot, then compares the resulting book stock with a physical
count sheet. Keep the `Variance` and `Result` dataclasses as they are. Standard library only.

## Arguments

- `journal` and `counts` are strings. Each is split with `str.splitlines()`; lines are numbered
  from 1 (separately for each string). On every line, everything from the first `#` to the end
  of the line is a comment and removed. Lines that are then empty or whitespace-only are
  ignored. Tokens are separated by runs of whitespace.
- `catalogue` maps a SKU to `(case_size, cases_per_pallet)`; either may be `None`.
- `as_of` is a `datetime.date`.

## Quantities and units

A quantity token is digits immediately followed by a unit: `ea` (each), `cs` (case) or `pl`
(pallet), lower case, e.g. `12ea`, `3cs`. In the journal the digits are `[1-9][0-9]*`; in the
count sheet `0|[1-9][0-9]*`. Everything is stored in eaches: `cs` is `case_size` eaches and needs
`case_size` to be set; `pl` is `case_size * cases_per_pallet` eaches and needs both to be set.
Using a unit the SKU's catalogue entry does not support is an error `"unit"`.

## Journal lines

```
YYYY-MM-DD RCV <loc> <sku> <qty> <lot> <exp>
YYYY-MM-DD ISS <loc> <sku> <qty>
YYYY-MM-DD MOV <from> <to> <sku> <qty>
YYYY-MM-DD ADJ <loc> <sku> <+qty|-qty> <lot>
```

- The date and `<exp>` are real calendar dates written `YYYY-MM-DD`. The keyword is upper case.
  `<loc>`, `<from>`, `<to>` match `[A-Z][A-Z0-9-]*`; `<sku>` matches `[A-Z0-9]+`; `<lot>`
  matches `[A-Za-z0-9]+`. ADJ's quantity is a quantity token with a mandatory leading `+` or `-`.
  `MOV` with `<from>` equal to `<to>` is a syntax error. Any other deviation (wrong token count,
  unknown keyword, bad token) is error `"syntax"`.
- A SKU missing from `catalogue` is error `"unknown-sku"`.
- Checks happen in the order syntax, unknown-sku, unit, then the movement-specific checks below;
  a line gets only the first error.

Lines are applied in order of their date; lines with the same date keep their order in the
journal. A line with an error changes nothing (no partial movements) and is reported as
`(line_number, reason)`.

Stock is held per `(loc, sku, lot)`. Each `(sku, lot)` has one expiry date, fixed by the first
`RCV` of that lot (in processing order).

- **RCV** adds the quantity to `(loc, sku, lot)`. If the `(sku, lot)` is already known with a
  different expiry date, the line is error `"lot-mismatch"`.
- **ISS** removes the quantity from `<loc>`, taking lots first-expiry-first: the lot with the
  earliest expiry date first, ties by lot id (ascending string order), each lot as far as
  needed. Lots whose expiry date is before the line's date are skipped (a lot expiring on the
  line's date may still be issued). If the usable stock at `<loc>` is less than the quantity, the
  line is error `"insufficient"`.
- **MOV** moves the quantity from `<from>` to `<to>`, taking lots in the same order as ISS but
  INCLUDING expired lots; each lot keeps its id and expiry. If the stock of the SKU at `<from>` is
  less than the quantity, error `"insufficient"`.
- **ADJ** changes one lot at `<loc>`. A negative adjustment larger than that lot's stock at `<loc>`
  is error `"insufficient"`. A positive adjustment of a `(sku, lot)` that has never been received
  is error `"unknown-lot"` (a known lot may be added at any location).

A lot whose stock reaches 0 disappears from the stock.

## Count sheet

Each count line is `<loc> <sku> <qty> [<qty> ...]` (at least one quantity; they are added).
Errors are `"syntax"`, `"unknown-sku"`, `"unit"` with the same rules and order as above.
Several valid lines for the same `(loc, sku)` are added together.

## Result

`reconcile` returns `Result(stock, errors, count_errors, variances, expired)`:

- `stock`: dict `{(loc, sku, lot): eaches}` holding only positive quantities after all lines.
- `errors`: journal errors `(line_number, reason)` sorted by line number. `count_errors` the
  same for the count sheet.
- `variances`: one `Variance(loc, sku, book, counted, diff)` for every `(loc, sku)` that has
  book stock (sum of all its lots, expired ones included) greater than 0 or at least one valid
  count line. `book` is the book stock in eaches (0 if none); `counted` the counted eaches, or
  `None` when not counted; `diff` is `counted - book`, or `None` when not counted. Sorted by
  `loc`, then `sku`.
- `expired`: tuples `(loc, sku, lot, exp, eaches)` for stock lots whose expiry date is before
  `as_of`, sorted by `exp`, then `loc`, `sku`, `lot`.
