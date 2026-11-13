"""Turning a cart into a priced receipt."""

from dataclasses import dataclass, field

from .promotions import apply_promotions
from .tax import TaxTable


@dataclass(frozen=True)
class LineTotal:
    """One priced cart line. All amounts in cents.

    gross = qty * unit; net = gross - discount; total = net + tax.
    """

    sku: str
    name: str
    qty: int
    unit_cents: int
    gross_cents: int
    discount_cents: int
    net_cents: int
    tax_cents: int
    total_cents: int


@dataclass(frozen=True)
class Receipt:
    """The priced cart.

    subtotal = sum of line gross; discount = sum of line discounts; tax = sum of line tax;
    total = subtotal - discount + tax + shipping + shipping_tax.
    """

    lines: list
    subtotal_cents: int
    discount_cents: int
    tax_cents: int
    shipping_cents: int
    shipping_tax_cents: int
    total_cents: int
    applied: list = field(default_factory=list)
    unused_codes: list = field(default_factory=list)


def _line(product, qty, discount, taxes):
    gross = qty * product.price_cents
    net = gross - discount
    tax = taxes.line_tax(net, product.tax_class)
    return LineTotal(product.sku, product.name, qty, product.price_cents, gross, discount, net,
                     tax, net + tax)


def price(cart, catalog, taxes=None, shipping=None, promotions=()):
    """Price every line of `cart` with `catalog` prices, `taxes` (default rates) and an
    optional `shipping` rule.

    A sku that is not in the catalog raises KeyError. Lines appear in cart order. Shipping
    is decided on the order's net amount (subtotal - discount) and taxed separately.
    """
    taxes = TaxTable() if taxes is None else taxes
    cart_lines = cart.lines
    products = [catalog.get(line.sku) for line in cart_lines]
    qtys = [line.qty for line in cart_lines]
    discounts, applied, unused = apply_promotions(products, qtys, list(promotions), cart.codes)
    lines = [_line(product, qty, discount, taxes)
             for product, qty, discount in zip(products, qtys, discounts)]
    subtotal = sum(lt.gross_cents for lt in lines)
    discount = sum(lt.discount_cents for lt in lines)
    tax = sum(lt.tax_cents for lt in lines)
    ship = ship_tax = 0
    if shipping is not None:
        ship = shipping.charge(subtotal - discount, has_lines=bool(lines))
        ship_tax = taxes.line_tax(ship, shipping.tax_class)
    return Receipt(lines, subtotal, discount, tax, ship, ship_tax,
                   subtotal - discount + tax + ship + ship_tax, applied, unused)
