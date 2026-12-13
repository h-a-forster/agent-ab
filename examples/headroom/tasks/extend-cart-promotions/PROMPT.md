Add promotions to `cartcalc`, the cart pricing library in this repository. Read `README.md`
first: its invariants stay true (all amounts integer cents, per-line tax on the net, shipping
decided on `subtotal - discount`, ...). The work touches `money.py`, `cart.py`, `pricing.py`,
`receipt.py`, a new `promotions.py` and `__init__.py`, which must export `Bundle`, `BuyXGetY`,
`PercentOff`, `AmountOff` and `allocate`. With no promotions, every result stays exactly as it
is today.

## API

1. **Promotion classes** (keyword arguments as named here; positional order as listed):
   - `Bundle(name, items, price_cents, code=None)`: `items` is a dict `{sku: count}`.
   - `BuyXGetY(name, sku, buy, get, code=None)`.
   - `PercentOff(name, percent, skus=None, category=None, code=None)`: `skus` a collection of
     skus.
   - `AmountOff(name, amount_cents, min_subtotal_cents=0, code=None, exclusive=False)`.

   The constructor raises `ValueError` for: an empty or non-string `name`; a `code` that is not
   `None` and is empty after stripping whitespace; an empty `items`, or an item count that is
   not an int >= 1; a `price_cents` or `min_subtotal_cents` that is not an int >= 0; `buy` or
   `get` not an int >= 1; `percent` not an int from 1 to 100; `amount_cents` not an int >= 1.
   (`bool` is not an acceptable int anywhere.)
2. **Coupon codes.** `Cart.add_code(code)` enters a code: it is stripped and upper-cased; an empty
   result is a `ValueError`; entering a code that is already there does nothing.
   `Cart.remove_code(code)` (same normalisation) withdraws it, `KeyError` if it was not entered.
   `Cart.codes` is a tuple of the normalised codes in the order entered.
3. `price(cart, catalog, taxes=None, shipping=None, promotions=())` takes a sequence of
   promotions. A promotion with `code=None` is always active; one with a code is active only
   when the cart holds that code (compared after the same normalisation). The `Receipt` gains
   `unused_codes`: the sorted list of cart codes that match no promotion's code in
   `promotions` (whether or not that promotion ended up giving a discount).
4. `allocate(amount, weights)` in `money.py`: splits a non-negative int `amount` over a list of
   non-negative int `weights` by the **largest remainder** method: each share starts as
   `amount * w // total` (`total = sum(weights)`); the cents still missing go one each to the
   shares with the largest remainders `amount * w % total`, ties to the earlier position. It
   returns a list of ints summing to `amount`. If all weights are 0 it returns all zeros when
   `amount` is 0 and raises `ValueError` otherwise.

## How promotions are applied

5. **Phases.** Active promotions are applied in four phases, always in this order whatever the
   order of the `promotions` argument: (1) bundles, (2) buy-X-get-Y, (3) percent-off, (4)
   amount-off. Within phases 1, 2 and 4, promotions of that kind are applied one after another
   in the order they appear in `promotions`.
6. **Consumed units.** Every line starts with all of its units available. Units used by a
   bundle or by a buy-X-get-Y group are consumed: later bundles, buy-X-get-Y and percent-off
   promotions only ever see the units still available.
7. **Bundle.** Applies only if every sku in `items` has a cart line. The number of sets is
   `min(available units of sku // count)` over its items. The saving per set is
   `sum(count * unit price) - price_cents`. If there are no sets or the saving is not positive,
   the bundle does nothing (and consumes nothing). Otherwise the discount is
   `sets * saving`; it is split over the bundle's lines with `allocate`, using the weights
   `count * unit price`, lines taken in cart order; and `sets * count` units of each item are
   consumed.
8. **Buy-X-get-Y** on the line of `sku` (nothing if the sku is not in the cart): with `a`
   available units, `groups = a // (buy + get)`; the discount is `groups * get * unit price`;
   `groups * (buy + get)` units are consumed. A zero discount does nothing.
9. **Percent-off.** A promotion matches a line when `skus` contains its sku or `category`
   equals its product's category (if both are given, either suffices; if neither, it matches
   every line). For each line, each matching promotion offers
   `round_half_up(available units * unit price * percent, 100)`. Percent-offs do not stack:
   the line gets only the largest offer (ties: the promotion earlier in `promotions`), and
   nothing if the largest offer is 0.
10. **Amount-off.** Each active amount-off is applied in turn to the order's current net amount
    (the sum of line nets after everything applied so far, earlier amount-offs included). It
    does nothing when that amount is 0 or below `min_subtotal_cents`. Otherwise the discount is
    `min(amount_cents, current net amount)`, split over all lines with `allocate` using the
    lines' current nets as weights (cart order). An `exclusive=True` amount-off does nothing if
    any line received a discount in phases 1-3 (earlier amount-offs do not count).
11. A line's `discount_cents` is the sum of everything it received; net, tax (per line, on the
    final net) and totals follow README invariants 3 and 4. Shipping is then decided on
    `subtotal - discount` as before, so a discount can bring an order back under
    `free_over_cents`.
12. **`Receipt.applied`** is a list of `(name, cents)` tuples, one for every promotion that
    gave a positive discount, with its total over all lines and sets, in application order
    (phase order; within a phase, the order of `promotions`). Promotions that gave nothing are
    left out.

## Rendering

13. `render` changes only when there are discounts: a line with a positive discount gets
    `" (-{discount})"` appended (`2 x Widget @ 3.50 = 7.00 (-0.70)`); when the receipt's
    discount is positive, a line `Discounts: -{discount}` follows `Subtotal:`, followed by one
    line `  {name}: -{cents}` (two leading spaces) per entry of `applied`, before `Shipping:` /
    `Tax:`. Amounts use `format_cents`.
