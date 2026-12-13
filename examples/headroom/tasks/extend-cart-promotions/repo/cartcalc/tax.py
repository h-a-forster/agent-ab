"""Tax rates and the per-line tax rule."""

from .money import round_half_up

TAX_CLASSES = ("standard", "reduced", "zero")

# Rates in basis points (1/100 of a percent).
DEFAULT_RATES = {"standard": 2000, "reduced": 500, "zero": 0}


class TaxTable:
    def __init__(self, rates=None):
        rates = dict(DEFAULT_RATES if rates is None else rates)
        for tax_class in TAX_CLASSES:
            rate = rates.get(tax_class)
            if not isinstance(rate, int) or isinstance(rate, bool) or not 0 <= rate <= 10000:
                raise ValueError(f"bad rate for {tax_class!r}: {rate!r}")
        self.rates = rates

    def line_tax(self, net_cents, tax_class):
        """Tax on a line's net amount: net * rate / 10000, rounded half up, per line."""
        return round_half_up(net_cents * self.rates[tax_class], 10000)
