"""Promotions and the engine that applies them to priced lines."""

from dataclasses import dataclass

from .money import allocate, round_half_up


def normalize_code(code):
    if not isinstance(code, str):
        raise TypeError("code must be a str")
    code = code.strip().upper()
    if not code:
        raise ValueError("empty code")
    return code


def _int(value, low, high=None):
    return (isinstance(value, int) and not isinstance(value, bool) and value >= low
            and (high is None or value <= high))


def _check_common(promo):
    if not isinstance(promo.name, str) or not promo.name:
        raise ValueError(f"bad promotion name {promo.name!r}")
    if promo.code is not None:
        normalize_code(promo.code)


@dataclass(frozen=True)
class Bundle:
    name: str
    items: dict
    price_cents: int
    code: str = None

    def __post_init__(self):
        _check_common(self)
        if not isinstance(self.items, dict) or not self.items:
            raise ValueError("a bundle needs items")
        for sku, count in self.items.items():
            if not isinstance(sku, str) or not _int(count, 1):
                raise ValueError(f"bad bundle item {sku!r}: {count!r}")
        if not _int(self.price_cents, 0):
            raise ValueError(f"bad bundle price {self.price_cents!r}")


@dataclass(frozen=True)
class BuyXGetY:
    name: str
    sku: str
    buy: int
    get: int
    code: str = None

    def __post_init__(self):
        _check_common(self)
        if not _int(self.buy, 1) or not _int(self.get, 1):
            raise ValueError("buy and get must be ints >= 1")


@dataclass(frozen=True)
class PercentOff:
    name: str
    percent: int
    skus: tuple = None
    category: str = None
    code: str = None

    def __post_init__(self):
        _check_common(self)
        if not _int(self.percent, 1, 100):
            raise ValueError(f"bad percent {self.percent!r}")

    def matches(self, product):
        if self.skus is None and self.category is None:
            return True
        return ((self.skus is not None and product.sku in self.skus)
                or (self.category is not None and product.category == self.category))


@dataclass(frozen=True)
class AmountOff:
    name: str
    amount_cents: int
    min_subtotal_cents: int = 0
    code: str = None
    exclusive: bool = False

    def __post_init__(self):
        _check_common(self)
        if not _int(self.amount_cents, 1) or not _int(self.min_subtotal_cents, 0):
            raise ValueError("bad amount-off amounts")


class _State:
    def __init__(self, products, qtys):
        self.products = products              # per line, cart order
        self.avail = list(qtys)               # unconsumed units per line
        self.gross = [q * p.price_cents for q, p in zip(qtys, products)]
        self.line_discount = [0] * len(products)
        self.order_discount = [0] * len(products)
        self.index = {p.sku: i for i, p in enumerate(products)}

    def net(self, i):
        return self.gross[i] - self.line_discount[i] - self.order_discount[i]


def _active(promo, codes):
    return promo.code is None or normalize_code(promo.code) in codes


def apply_promotions(products, qtys, promotions, codes):
    """Discounts for lines given as parallel lists of products and quantities.

    Returns (discounts per line, applied [(name, cents)], unused codes).
    """
    st = _State(products, qtys)
    active = [p for p in promotions if _active(p, codes)]
    applied = []

    for promo in (p for p in active if isinstance(p, Bundle)):
        if any(sku not in st.index for sku in promo.items):
            continue
        rows = [(st.index[sku], count) for sku, count in promo.items.items()]
        rows.sort()
        sets = min(st.avail[i] // count for i, count in rows)
        per_set = sum(count * products[i].price_cents for i, count in rows)
        saving = per_set - promo.price_cents
        if sets == 0 or saving <= 0:
            continue
        total = sets * saving
        shares = allocate(total, [count * products[i].price_cents for i, count in rows])
        for (i, count), share in zip(rows, shares):
            st.line_discount[i] += share
            st.avail[i] -= sets * count
        applied.append((promo.name, total))

    for promo in (p for p in active if isinstance(p, BuyXGetY)):
        i = st.index.get(promo.sku)
        if i is None:
            continue
        groups = st.avail[i] // (promo.buy + promo.get)
        total = groups * promo.get * products[i].price_cents
        if total == 0:
            continue
        st.line_discount[i] += total
        st.avail[i] -= groups * (promo.buy + promo.get)
        applied.append((promo.name, total))

    percents = [p for p in active if isinstance(p, PercentOff)]
    percent_totals = [0] * len(percents)
    for i, product in enumerate(products):
        best, best_k = 0, None
        for k, promo in enumerate(percents):
            if not promo.matches(product):
                continue
            off = round_half_up(st.avail[i] * product.price_cents * promo.percent, 100)
            if off > best:
                best, best_k = off, k
        if best_k is not None:
            st.line_discount[i] += best
            percent_totals[best_k] += best
    applied.extend((promo.name, total) for promo, total in zip(percents, percent_totals)
                   if total)

    any_line_discount = any(st.line_discount)
    for promo in (p for p in active if isinstance(p, AmountOff)):
        if promo.exclusive and any_line_discount:
            continue
        nets = [st.net(i) for i in range(len(products))]
        base = sum(nets)
        if base == 0 or base < promo.min_subtotal_cents:
            continue
        total = min(promo.amount_cents, base)
        for i, share in enumerate(allocate(total, nets)):
            st.order_discount[i] += share
        applied.append((promo.name, total))

    promo_codes = {normalize_code(p.code) for p in promotions if p.code is not None}
    unused = sorted(c for c in codes if c not in promo_codes)
    discounts = [a + b for a, b in zip(st.line_discount, st.order_discount)]
    return discounts, applied, unused
