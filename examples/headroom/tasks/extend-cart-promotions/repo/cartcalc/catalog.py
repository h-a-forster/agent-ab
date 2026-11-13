"""Products and the catalog that holds them."""

from dataclasses import dataclass

from .tax import TAX_CLASSES


@dataclass(frozen=True)
class Product:
    """A sellable item. `price_cents` is the tax-exclusive unit price."""

    sku: str
    name: str
    price_cents: int
    category: str = "general"
    tax_class: str = "standard"

    def __post_init__(self):
        if not isinstance(self.sku, str) or not self.sku:
            raise ValueError(f"bad sku {self.sku!r}")
        if not isinstance(self.name, str) or not self.name:
            raise ValueError(f"bad name {self.name!r}")
        if (not isinstance(self.price_cents, int) or isinstance(self.price_cents, bool)
                or self.price_cents < 0):
            raise ValueError(f"bad price for {self.sku}: {self.price_cents!r}")
        if self.tax_class not in TAX_CLASSES:
            raise ValueError(f"unknown tax class {self.tax_class!r}")


class Catalog:
    def __init__(self, products=()):
        self._products = {}
        for product in products:
            self.add(product)

    def add(self, product):
        if product.sku in self._products:
            raise ValueError(f"duplicate sku {product.sku!r}")
        self._products[product.sku] = product

    def get(self, sku):
        """The product with this sku; KeyError if there is none."""
        return self._products[sku]

    def __contains__(self, sku):
        return sku in self._products

    def skus(self):
        return sorted(self._products)
