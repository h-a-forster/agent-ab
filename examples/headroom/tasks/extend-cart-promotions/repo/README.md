# cartcalc

Shopping-cart pricing in integer cents: a catalog of products, a cart of quantities, per-line
tax, and a plain-text receipt.

```python
from cartcalc import Cart, Catalog, Product, price, render

catalog = Catalog([
    Product("W1", "Widget", 350),
    Product("B1", "Book", 1299, category="books", tax_class="reduced"),
])
cart = Cart()
cart.add("W1", 2)
cart.add("B1")
print(render(price(cart, catalog)))
# 2 x Widget @ 3.50 = 7.00
# 1 x Book @ 12.99 = 12.99
# Subtotal: 19.99
# Tax: 2.05
# Total: 22.04
```

## Modules

* `cartcalc/money.py`    `parse_price`, `format_cents`, `round_half_up`
* `cartcalc/catalog.py`  `Product(sku, name, price_cents, category, tax_class)`, `Catalog`
* `cartcalc/cart.py`     `Cart` (`add`, `set_qty`, `remove`, `lines`), `Line`
* `cartcalc/tax.py`      `TaxTable` (rates in basis points per tax class), `line_tax`
* `cartcalc/shipping.py` `Shipping(fee_cents, free_over_cents=None, tax_class="standard")`
* `cartcalc/pricing.py`  `price(cart, catalog, taxes=None, shipping=None)` -> `Receipt` of `LineTotal`s
* `cartcalc/receipt.py`  `render(receipt)`

## Invariants

1. All amounts are ints in cents; no floats anywhere. Prices are tax-exclusive.
2. The cart has one line per sku, in the order skus were first added (a sku removed and
   added again goes to the end). Receipt lines follow cart order.
3. Per line: `gross = qty * unit`, `net = gross - discount`, `tax = round_half_up(net *
   rate, 10000)` computed per line on the net, `total = net + tax`. A line's discount is never
   negative and never more than its gross.
4. Receipt: `subtotal` is the sum of line gross, `discount` the sum of line discounts, `tax`
   the sum of line taxes, `total = subtotal - discount + tax + shipping + shipping_tax`.
5. Shipping: with a `Shipping` rule, the fee is charged unless the cart is empty or
   `free_over_cents` is set and `subtotal - discount >= free_over_cents`. Shipping tax is
   `line_tax(fee, shipping.tax_class)`. Without a rule both are 0.
6. `round_half_up(n, d)` rounds `n / d` to the nearest int, halves up.
7. Rendering: each line `"{qty} x {name} @ {unit} = {gross}"`, then `Subtotal:`, `Shipping:`
   (only when shipping was charged), `Tax:` (line tax plus shipping tax) and `Total:` lines,
   amounts formatted by `format_cents`, every line ending with `"\n"`.

Run the tests with `python -m unittest discover -s tests -t .`.
