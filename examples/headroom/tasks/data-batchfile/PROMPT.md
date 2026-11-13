Implement `read_file(text)` in `batchfile.py`. It reads a fixed-width payment batch file and
validates it. Keep the `Entry`, `Batch` and `ReadResult` dataclasses as they are. Standard
library only; amounts are `decimal.Decimal`.

## Lines

`text` is split with `str.splitlines()`; lines are numbered from 1. Lines that are empty or
whitespace-only are ignored. Every other line is a record of exactly 80 characters: shorter lines
are padded with spaces on the right; a longer line gets error `"length"`. Column positions below
are 1-based and inclusive. Column 1 is the record type `H`, `D` or `T`; anything else gets error
`"type"`. A record with a `length` or `type` error is otherwise ignored.

## Field types

- **date**: 8 digits `YYYYMMDD` forming a real date.
- **zoned amount** (signed, two implied decimals): all characters but the last are digits; the
  last character carries the last digit and the sign: `0`-`9` and `{` (0), `A`-`I` (1-9) are
  positive; `}` (0), `J`-`R` (1-9) are negative. `00000001234D` is +123.44, `0000000500}` is
  -50.00. The value is a `Decimal`.

## Records

| type | columns | field |
|---|---|---|
| H | 2-9 | batch date (date) |
| H | 10-15 | batch id: 6 characters, each `A`-`Z` or `0`-`9` |
| H | 16-18 | currency: 3 characters `A`-`Z` |
| D | 2-11 | account: 10 digits; the last digit is the Luhn check digit of the first nine |
| D | 12-41 | name: right-trimmed, must not be empty |
| D | 42-52 | amount (zoned amount, 11 characters), must not be zero |
| D | 53-60 | value date: 8 spaces (meaning the batch date) or a date not before the batch date |
| D | 61-62 | transaction code `CR`, `DR` or `RV` |
| D | 63-74 | reference: right-trimmed (may be empty) |
| T | 2-7 | record count: 6 digits |
| T | 8-20 | hash total: 13 digits |
| T | 21-35 | net total (zoned amount, 15 characters) |

All other columns are ignored.

**Luhn**: going from the rightmost of the first nine digits leftwards, double every other digit
starting with that rightmost one, subtract 9 from doubled values above 9, and add all nine
results; the check digit is `(10 - sum % 10) % 10`.

## Batches

A batch is an `H` record, then `D` records, then a `T` record.

- An `H` opens a batch. If one is already open, it gets error `"missing-trailer"` (with that
  batch's own header line number) and is closed first.
- A `D` or `T` with no open batch, and any `length` or `type` error outside a batch, go to the
  file-level error list (`D`/`T` with error `"sequence"`); the record is ignored.
- A `T` closes the open batch. At the end of the text an open batch gets `"missing-trailer"` (with
  its header line number).
- Inside a batch, all errors go to the batch.

**Header**: if any of its three fields is invalid, the batch gets error `"header"` (the batch is
still opened; its details use no batch date, so a non-blank value date then only has to be a
real date, and a blank one gives `value_date = None`). A valid batch id that was already used by an
earlier batch in the text gets error `"duplicate-id"`.

**Details** are checked in this order and get only the first failing error: `"account"`,
`"name"`, `"amount"`, `"date"` (value date), `"code"`, then `"sign"`: a `CR` amount must be
positive and a `DR` amount negative (an `RV` may have either sign). Then, for an `RV` only,
`"reversal"`: there must be an earlier entry of the same batch that is a `CR` or `DR` without
errors and not yet reversed, with the same non-empty reference, the same account, and the exact
negated amount. If several match, the earliest is reversed. A valid reversal removes that entry
from the batch's entries and is not an entry itself.

**Trailer**: if any of its fields is malformed it gets error `"trailer"` and no other trailer
checks are made. Otherwise:

1. `"count"` if the record count differs from the number of `D` records in the batch (all of
   them, with or without errors);
2. only when no `D` record of the batch has an error: `"hash"` if the hash total differs from
   the sum of all account numbers (as integers) modulo 10^13, and `"total"` if the net total
   differs from the sum of all `D` amounts (reversals and reversed entries included).

Each check that fails is reported (so a trailer can get `count`, `hash` and `total`).

## Result

`read_file` returns `ReadResult(batches, errors)`:

- `batches`: one `Batch(batch_id, date, currency, status, entries, errors)` per `H`, in order.
  `batch_id`, `date` (a `datetime.date`) and `currency` are `None` when that field is invalid.
  `status` is `"accepted"` when the batch has no errors, else `"rejected"`. `entries` is the
  list of valid `CR`/`DR` entries that were not reversed, in line order:
  `Entry(line, account, name, amount, value_date, code, reference)` with `account` a string,
  `value_date` a `date` (the batch date when blank). `errors` is a list of
  `(line_number, code)` sorted by line number; errors on a header line come in the order
  `header`, `duplicate-id`, `missing-trailer`, and on a trailer line `count`, `hash`, `total`.
- `errors`: the file-level `(line_number, code)` list, sorted by line number.
