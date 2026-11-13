"""The shopping cart: quantities per sku, in the order the skus were first added."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    sku: str
    qty: int


def _check_qty(qty, allow_zero=False):
    if not isinstance(qty, int) or isinstance(qty, bool) or qty < (0 if allow_zero else 1):
        raise ValueError(f"bad quantity {qty!r}")


class Cart:
    """One line per sku. Lines keep the order in which their sku was first added; a sku that
    is removed and added again goes to the end."""

    def __init__(self):
        self._qty = {}
        self._codes = []

    def add_code(self, code):
        """Enter a coupon code (stripped and upper-cased; entering it again does nothing)."""
        from .promotions import normalize_code
        code = normalize_code(code)
        if code not in self._codes:
            self._codes.append(code)

    def remove_code(self, code):
        """Withdraw a code; KeyError if it was not entered."""
        from .promotions import normalize_code
        code = normalize_code(code)
        if code not in self._codes:
            raise KeyError(code)
        self._codes.remove(code)

    @property
    def codes(self):
        return tuple(self._codes)

    def add(self, sku, qty=1):
        _check_qty(qty)
        self._qty[sku] = self._qty.get(sku, 0) + qty

    def set_qty(self, sku, qty):
        """Set the quantity of a sku; 0 removes its line."""
        _check_qty(qty, allow_zero=True)
        if qty == 0:
            self._qty.pop(sku, None)
        else:
            self._qty[sku] = qty

    def remove(self, sku):
        """Remove the line of a sku; KeyError if it is not in the cart."""
        del self._qty[sku]

    @property
    def lines(self):
        return [Line(sku, qty) for sku, qty in self._qty.items()]

    def __len__(self):
        return len(self._qty)

    def __bool__(self):
        return bool(self._qty)
