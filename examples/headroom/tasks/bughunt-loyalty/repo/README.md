# loyalty

Points, tiers and redemptions for a retail loyalty programme. Amounts are integer cents;
dates are `datetime.date` values passed in by the caller (the library never reads the clock).

```python
from datetime import date
from loyalty import Account

acct = Account("M-001")
acct.purchase(date(2024, 3, 2), [("grocery", 4250), ("fuel", 3000)], ref="T1")   # 103 points
acct.balance(date(2024, 3, 2))                                                   # 103
```

All behaviour below is documented behaviour. `LoyaltyError` (a `ValueError`) is raised for
invalid requests; `InsufficientPoints` is a subclass of it. Every validation happens before
any state changes, so a rejected call leaves the account unchanged.

## Earning rules (`loyalty.rules`)

* Categories and points per whole currency unit (100 cents): `grocery` 1, `fuel` 2,
  `dining` 3, `electronics` 1, `giftcard` 0. Any other category is a `LoyaltyError`.
* Lines are `[(category, cents), ...]`: non-empty, each amount a positive `int`.
* Tiers, from lowest: `bronze` (qualifying spend >= 0, multiplier 1), `silver` (>= 50 000
  cents, multiplier 1.25), `gold` (>= 150 000 cents, multiplier 1.5). Thresholds are
  inclusive. An unknown tier name is a `LoyaltyError`.
* `round_half_away(x)`: nearest integer, exact halves away from zero (`2.5 -> 3`,
  `-2.5 -> -3`, `12.5 -> 13`). `line_points(category, cents, multiplier)` is
  `round_half_away(cents * rate * multiplier / 100)` computed exactly (no floats); `cents` may
  be negative (refunds), giving the mirror image of the positive result.
* `quote(lines, tier)`: the sum of the rounded points of each line (lines are rounded one by
  one, not as a total).

## Tiers

Qualifying spend on a date is the net sum of qualifying cents dated within the **365 days
ending on that date**, both ends inclusive (for 2024-12-31 that is 2024-01-02 ..
2024-12-31). Purchases add the cents of their non-`giftcard` lines on the purchase date;
refunds subtract the refunded non-`giftcard` cents on the refund date.

* `Account.qualifying_spend(as_of)`, `Account.tier_on(as_of)` (tier name for that spend) and
  `Account.next_tier_gap(as_of)` (`(next tier name, cents still needed)`, or `None` at gold)
  accept any date.
* A purchase earns at the tier of the **day before** the purchase date (so it never counts
  towards its own tier).

## Point lots and expiry

Each purchase that earns points creates a lot. Points of a purchase expire on the **last day
of the 12th month after the month of the purchase** (`expiry_for(date(2024, 1, 15))` is
2025-01-31; `expiry_for(date(2024, 2, 29))` is 2025-02-28). A lot can be used from its earn
date **up to and including** its expiry date; it is expired from the next day on.

`award_bonus(d, points, valid_days)` creates a bonus lot usable for `valid_days` days
starting on `d` (expires on `d + valid_days - 1`). Both arguments are positive integers.

## Account operations

Operations (`purchase`, `refund`, `award_bonus`, `redeem`, `reverse_redemption`) and the
queries `balance` and `expiring` must come in date order: a date earlier than the latest
operation date is a `LoyaltyError` (equal dates are fine). `preview` and the tier queries
accept any date.

* `purchase(d, lines, ref) -> int`: `ref` is a new non-empty string. Returns the points
  earned (`quote(lines, tier on the day before d)`).
* `preview(d, lines) -> int`: what `purchase(d, lines, ...)` would earn, recording nothing.
* `refund(d, ref, lines) -> int`: refunds part of purchase `ref`. The refunded cents per
  category, summed over all refunds of that purchase, may not exceed what the purchase had in
  that category. Returns the points taken back, a negative number (or 0): the sum of
  `line_points(category, -cents, m)` per line, where `m` is the multiplier the purchase was
  earned at. Those points are deducted from the usable lots in consumption order (below); if
  there are not enough usable points the shortfall is forgiven.
* `balance(as_of) -> int`: remaining points of the lots usable on `as_of`.
* `redeem(d, points) -> str`: `points` is a multiple of 100 and at least 500, else
  `LoyaltyError`; more than `balance(d)` is `InsufficientPoints`. Points are consumed from
  usable lots in **consumption order: earliest expiry date first, ties in the order the lots
  were created**. Returns a redemption id `"R1"`, `"R2"`, ... (in redemption order).
* `reverse_redemption(d, rid) -> int`: gives the points of redemption `rid` back to **the
  very lots they were taken from**, each keeping its original expiry date (points restored to
  a lot that has already expired stay expired). Returns the number of points. Unknown ids and
  reversing twice are a `LoyaltyError`.
* `expiring(as_of, days=30) -> [(date, points), ...]`: usable points whose expiry date is
  between `as_of` and `as_of + days` inclusive, summed per expiry date, sorted by date. Lots
  with no remaining points are left out. `days` is a non-negative `int`.

## Statements (`loyalty.statements`)

`statement(account, as_of, days=30)` returns `Statement(member_id, as_of, tier,
qualifying_spend, next_tier, balance, expiring)` from the methods above.
`format_statement(st)` renders it as lines joined with `\n`:

```text
Member M-001 - 2024-03-02
Tier: bronze (72.50 qualifying)
Spend 427.50 more for silver
Points: 103
```

The third line is `Top tier reached` at gold. Then one line `  {points} expire on {YYYY-MM-DD}`
(two leading spaces) per `expiring` entry, in its order. Amounts are cents shown with two
decimals.

Run the tests with `python -m unittest discover -s tests -t .`.
