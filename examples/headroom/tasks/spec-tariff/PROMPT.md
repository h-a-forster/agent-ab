Implement `bill(plan, readings, days)` in `tariff.py` (it is a stub now): a time-of-use
electricity billing engine. Follow the specification below exactly; everything in it is
checked. Standard library only.

## Interface

```python
class TariffError(ValueError): ...

@dataclass(frozen=True)
class Bill:
    total_cents: int
    wh_by_band: dict[str, int]
    days_capped: list[int]
    unmetered_minutes: int
    minimum_applied: bool

def bill(plan: dict, readings: list[tuple[int, int, int]], days: int) -> Bill: ...
```

Keep `TariffError` and `Bill` as defined in the stub.

## The billing period

The period is `days` consecutive days (`days` is an `int` >= 1, otherwise `TariffError`).
Time is measured in whole minutes from the start of the period: minute `t` lies on day
`t // 1440` at minute-of-day `t % 1440`. Day 0 is a Monday, so day `d` is a weekend day when
`d % 7` is 5 or 6.

## The plan

`plan` is a dict with these keys (any other key is a `TariffError`):

- `"bands"` (required): a non-empty list of dicts `{"name": str, "from": "HH:MM", "to": "HH:MM",
  "rate": str}`. `rate` is a decimal string (cents per kWh, `>= 0`, parsed with `decimal.Decimal`).
  Times are exactly five characters `HH:MM` with `HH` in `00`-`24` and `MM` in `00`-`59`;
  `24:00` is allowed only as `"to"` and no other time with `HH` = `24` is valid. A band covers the
  minutes-of-day from `from` (inclusive) to `to` (exclusive). When `from` is later than `to` the
  band wraps over midnight (`"22:00"`-`"06:00"` covers 22:00-24:00 and 00:00-06:00).
  `from` equal to `to` is invalid. Names must be non-empty, unique, and not `"weekend"`. Every
  minute of the day must be covered by exactly one band (no gaps, no overlaps).
- `"standing"`: decimal string, cents per day, `>= 0`; default `"0"`.
- `"weekend_rate"`: decimal string (cents per kWh, `>= 0`) or `None` (default). When set, every
  minute of a weekend day belongs to a pseudo-band named `"weekend"` with this rate, instead of
  its normal band.
- `"free_wh"`: int `>= 0`, default `0`: a free allowance (see Charging).
- `"daily_cap"`: decimal string (cents, `>= 0`) or `None` (default).
- `"minimum_cents"`: int `>= 0`, default `0`.

Any malformed or out-of-range value (wrong type, unparsable decimal, negative value, bad time)
raises `TariffError`. `bool` is not accepted where an `int` is required.

## Readings

Each reading is a tuple `(start, end, wh)` of ints: `wh` watt-hours consumed uniformly over the
minutes `start` (inclusive) to `end` (exclusive). Requirements, each a `TariffError` when
violated: `0 <= start < end <= days * 1440`, `wh >= 0`, and no two readings share a minute
(touching, as in `(0, 60, ..)` and `(60, 120, ..)`, is fine). Readings may arrive in any order.

## Splitting a reading

A reading is split into **pieces**: the maximal runs of consecutive minutes within it that share
the same day and the same band (the `"weekend"` pseudo-band on weekend days when `weekend_rate`
is set). So a piece never crosses midnight or a band boundary. Its `wh` is divided among its
pieces in proportion to their minute counts, in whole watt-hours, by largest remainder: piece
`i` with `m_i` minutes out of the reading's `M` first gets `floor(wh * m_i / M)`; the watt-hours
still unassigned are then handed out one each to the pieces with the largest remainder
`(wh * m_i) mod M`, ties going to the piece that comes earlier in time.

## Charging

1. **Free allowance.** Process all pieces of all readings in chronological order (by their first
   minute). The first `free_wh` watt-hours of the period are free: each piece takes as much of the
   remaining allowance as it can (up to its own watt-hours); only the rest of the piece is charged.
2. **Energy charge.** A piece's charge is `charged_wh / 1000 * rate` cents, exact (`Decimal`, no
   rounding), using its band's rate.
3. **Daily cap.** A day's energy charge is the sum of the charges of the pieces on that day. If
   `daily_cap` is set and a day's energy charge is greater than it, that day's energy charge
   becomes `daily_cap`; such days are listed in `days_capped` (ascending).
4. **Standing charge.** `standing` is charged for every day of the period, including days
   without readings.
5. **Total.** The exact sum of all (capped) daily energy charges plus all standing charges,
   rounded once, at the end, to whole cents with round-half-even.
6. **Minimum.** If that rounded total is below `minimum_cents`, the total is `minimum_cents` and
   `minimum_applied` is `True`; otherwise `minimum_applied` is `False`.

## The result

- `total_cents`: as above, an `int`.
- `wh_by_band`: watt-hours per band summed over all pieces (before the free allowance), with a
  key for every band in plan order, including bands with 0, followed by `"weekend"` last if and
  only if `weekend_rate` is set.
- `days_capped`: as above.
- `unmetered_minutes`: the number of minutes of the period not covered by any reading.
- `minimum_applied`: as above.
