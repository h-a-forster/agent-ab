Implement `process(text, start, end, bucket=timedelta(hours=1), max_gap=2)` in
`sensorclean.py`. It cleans a raw export of sensor readings and aggregates each sensor into
fixed time buckets. Keep the `Bucket` and `Report` dataclasses as they are. Standard library
only. All arithmetic on values is done with `decimal.Decimal` in the default context (never
`float`).

## Arguments

`start` and `end` must be timezone-aware datetimes with `end > start`; `bucket` must be a
positive `timedelta` and `end - start` an exact multiple of it; `max_gap` must be an `int >= 0`.
Otherwise raise `ValueError` (before looking at `text`).

## Lines

`text` is split with `str.splitlines()`; lines are numbered from 1. A line that is empty or
whitespace-only, or whose first non-whitespace character is `#`, is ignored.

Every other line is a list of tokens separated by runs of spaces and/or tabs (leading and
trailing whitespace ignored). Each token must be `key=value` with a non-empty key and a non-empty
value (split at the first `=`). The keys `sensor`, `at`, `value` and `unit` are required; other
keys are ignored; the same key twice is not allowed.

- `sensor` matches `[THP][0-9A-Za-z]+`. The first letter is the sensor kind: `T` temperature,
  `H` humidity, `P` pressure.
- `at` is `YYYY-MM-DDTHH:MM:SS` immediately followed by `Z` or by an offset `+HH:MM` / `-HH:MM`.
  It must be a real date and time. Readings are compared and bucketed by their UTC instant.
- `value` matches `[+-]?[0-9]+(\.[0-9]+)?` and is read as a `Decimal`.

A line that breaks any rule in this section is rejected with reason `"syntax"`.

## Units, conversion, range

Allowed units (case-sensitive) and their conversion to the canonical unit:

| kind | unit | conversion |
|---|---|---|
| T | `C` | as is |
| T | `F` | `(v - 32) * 5 / 9`, evaluated left to right |
| T | `K` | `v - Decimal("273.15")` |
| H | `%` | as is |
| P | `hPa` | as is |
| P | `kPa` | `v * 10` |
| P | `mmHg` | `v * Decimal("1.333224")` |

A unit that is not allowed for the sensor's kind: reason `"unit"`. After conversion the value
must lie in the inclusive range T `-60`..`60`, H `0`..`100`, P `870`..`1085`; otherwise reason
`"range"`.

## Same instant

Among the readings that passed the steps above, readings of the same sensor at the same UTC
instant are grouped. If all converted values in a group are equal (as `Decimal`s, so `20.0 C`
and `68 F` are equal), only the reading with the lowest line number is kept and the others are
dropped silently (not reported). If they are not all equal, every reading of the group is
rejected with reason `"conflict"`.

## Spikes

Then, per sensor, take the remaining readings in time order. A reading that has both a previous
and a next reading in that order is a spike when it differs from each of them by strictly more
than the limit (T `5`, H `10`, P `8`, in canonical units) and in the same direction (above both
or below both). All spikes are found on the same series first and then removed, so a reading is
compared with its neighbours even when one of them is itself a spike. Spikes are rejected with
reason `"spike"`. The first and last reading of a sensor are never spikes.

This whole cleaning (every step above) uses all lines, including readings outside
`[start, end)`.

## Buckets

The window `[start, end)` is cut into consecutive buckets of length `bucket`, the first starting
at `start`. A reading belongs to the bucket whose half-open interval contains it; readings
outside the window are not aggregated.

`Report.series` has one entry for every sensor with at least one accepted reading inside the
window, with keys in ascending string order (insert them in that order). Each entry is a list
with one `Bucket(start, value, flag)` per bucket in time order, `start` being the bucket start
as a datetime in UTC (`tzinfo` with offset 0):

- A bucket with readings has flag `"m"` and value = sum of its values / their count, rounded to
  one decimal place with `ROUND_HALF_UP` (e.g. `Decimal("20.0")`, `Decimal("-0.1")` for
  `-0.05`).
- A run of `n` consecutive empty buckets that has a measured bucket immediately before it (value
  `a`) and immediately after it (value `b`) and `n <= max_gap` is filled by linear
  interpolation: the `k`-th bucket of the run (`k = 1..n`) gets `a + (b - a) * k / (n + 1)`
  rounded to one decimal with `ROUND_HALF_UP`, flag `"i"`. `a` and `b` are the rounded bucket
  values.
- Every other empty bucket has value `None` and flag `"-"`.

## Rejections

`Report.rejected` is a list of `(line_number, reason)` for every rejected line, sorted by line
number. A line gets only the reason of the first step that rejects it.
