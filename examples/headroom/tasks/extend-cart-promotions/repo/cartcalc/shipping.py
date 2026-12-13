"""Shipping charges."""

from .tax import TAX_CLASSES


class Shipping:
    """A flat shipping fee, waived when the order is large enough.

    `fee_cents` is charged unless `free_over_cents` is set and the order amount it is compared
    with (see `pricing.price`) is at least `free_over_cents`. An empty cart never pays
    shipping. The fee is taxed with `tax_class`.
    """

    def __init__(self, fee_cents, free_over_cents=None, tax_class="standard"):
        for value in (fee_cents, free_over_cents):
            if value is not None and (not isinstance(value, int) or isinstance(value, bool)
                                      or value < 0):
                raise ValueError(f"bad amount {value!r}")
        if fee_cents is None:
            raise ValueError("fee_cents is required")
        if tax_class not in TAX_CLASSES:
            raise ValueError(f"unknown tax class {tax_class!r}")
        self.fee_cents = fee_cents
        self.free_over_cents = free_over_cents
        self.tax_class = tax_class

    def charge(self, order_cents, has_lines=True):
        """The fee for an order amount (0 when waived or when there are no lines)."""
        if not has_lines:
            return 0
        if self.free_over_cents is not None and order_cents >= self.free_over_cents:
            return 0
        return self.fee_cents
