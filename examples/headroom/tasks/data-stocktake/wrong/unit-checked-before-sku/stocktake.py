"""Replay a warehouse movement journal lot by lot and compare it with a count sheet."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Variance:
    loc: str
    sku: str
    book: int
    counted: int | None
    diff: int | None


@dataclass
class Result:
    stock: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    count_errors: list = field(default_factory=list)
    variances: list = field(default_factory=list)
    expired: list = field(default_factory=list)


DATE_RE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
LOC_RE = re.compile(r"[A-Z][A-Z0-9-]*")
SKU_RE = re.compile(r"[A-Z0-9]+")
LOT_RE = re.compile(r"[A-Za-z0-9]+")
JQTY_RE = re.compile(r"([1-9][0-9]*)(ea|cs|pl)")
CQTY_RE = re.compile(r"(0|[1-9][0-9]*)(ea|cs|pl)")
ADJ_RE = re.compile(r"([+-])([1-9][0-9]*)(ea|cs|pl)")


class _Err(Exception):
    pass


def _date(tok):
    m = DATE_RE.fullmatch(tok)
    if not m:
        raise _Err("syntax")
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        raise _Err("syntax")


def _check(regex, tok):
    if not regex.fullmatch(tok):
        raise _Err("syntax")
    return tok


def _lines(text):
    for no, raw in enumerate(text.splitlines(), 1):
        tokens = raw.split("#", 1)[0].split()
        if tokens:
            yield no, tokens


def _eaches(catalogue, sku, n, unit):
    case, per_pallet = catalogue[sku]
    if unit == "ea":
        return n
    if unit == "cs":
        if case is None:
            raise _Err("unit")
        return n * case
    if case is None or per_pallet is None:
        raise _Err("unit")
    return n * case * per_pallet


def _parse_journal(tokens):
    """Return (date, kind, fields, (sku, qty_parts)) or raise _Err('syntax')."""
    if len(tokens) < 2:
        raise _Err("syntax")
    when = _date(tokens[0])
    kind = tokens[1]
    shapes = {"RCV": 7, "ISS": 5, "MOV": 6, "ADJ": 6}
    if kind not in shapes or len(tokens) != shapes[kind]:
        raise _Err("syntax")
    t = tokens
    if kind == "RCV":
        m = _check(JQTY_RE, t[4]) and JQTY_RE.fullmatch(t[4])
        return when, kind, dict(loc=_check(LOC_RE, t[2]), sku=_check(SKU_RE, t[3]), n=int(m[1]), unit=m[2],
                                lot=_check(LOT_RE, t[5]), exp=_date(t[6]))
    if kind == "ISS":
        m = _check(JQTY_RE, t[4]) and JQTY_RE.fullmatch(t[4])
        return when, kind, dict(loc=_check(LOC_RE, t[2]), sku=_check(SKU_RE, t[3]), n=int(m[1]), unit=m[2])
    if kind == "MOV":
        src, dst = _check(LOC_RE, t[2]), _check(LOC_RE, t[3])
        if src == dst:
            raise _Err("syntax")
        m = _check(JQTY_RE, t[5]) and JQTY_RE.fullmatch(t[5])
        return when, kind, dict(src=src, dst=dst, sku=_check(SKU_RE, t[4]), n=int(m[1]), unit=m[2])
    m = _check(ADJ_RE, t[4]) and ADJ_RE.fullmatch(t[4])
    return when, kind, dict(loc=_check(LOC_RE, t[2]), sku=_check(SKU_RE, t[3]),
                            n=int(m[2]) * (-1 if m[1] == "-" else 1), unit=m[3], lot=_check(LOT_RE, t[5]))


def reconcile(journal, counts, catalogue, as_of):
    result = Result()
    parsed = []
    for no, tokens in _lines(journal):
        try:
            when, kind, f = _parse_journal(tokens)
        except _Err as e:
            result.errors.append((no, str(e)))
            continue
        parsed.append((when, no, kind, f))
    parsed.sort(key=lambda p: (p[0], p[1]))

    stock = {}  # (loc, sku, lot) -> qty
    expiry = {}  # (sku, lot) -> date

    def lots_at(loc, sku, when=None):
        found = [(expiry[(s, lot)], lot) for (l, s, lot), q in stock.items() if l == loc and s == sku]
        if when is not None:
            found = [x for x in found if x[0] >= when]
        return [lot for _, lot in sorted(found)]

    def take(loc, sku, qty, lots):
        taken = []
        for lot in lots:
            if qty == 0:
                break
            have = stock[(loc, sku, lot)]
            n = min(have, qty)
            qty -= n
            taken.append((lot, n))
        for lot, n in taken:
            stock[(loc, sku, lot)] -= n
            if stock[(loc, sku, lot)] == 0:
                del stock[(loc, sku, lot)]
        return taken

    for when, no, kind, f in parsed:
        try:
            sku = f["sku"]
            if f["unit"] != "ea" and sku not in catalogue:
                raise _Err("unit")
            if sku not in catalogue:
                raise _Err("unknown-sku")
            qty = _eaches(catalogue, sku, abs(f["n"]), f["unit"])
            if kind == "RCV":
                known = expiry.get((sku, f["lot"]))
                if known is not None and known != f["exp"]:
                    raise _Err("lot-mismatch")
                expiry[(sku, f["lot"])] = f["exp"]
                key = (f["loc"], sku, f["lot"])
                stock[key] = stock.get(key, 0) + qty
            elif kind == "ISS":
                lots = lots_at(f["loc"], sku, when)
                if sum(stock[(f["loc"], sku, lot)] for lot in lots) < qty:
                    raise _Err("insufficient")
                take(f["loc"], sku, qty, lots)
            elif kind == "MOV":
                lots = lots_at(f["src"], sku)
                if sum(stock[(f["src"], sku, lot)] for lot in lots) < qty:
                    raise _Err("insufficient")
                for lot, n in take(f["src"], sku, qty, lots):
                    key = (f["dst"], sku, lot)
                    stock[key] = stock.get(key, 0) + n
            else:
                key = (f["loc"], sku, f["lot"])
                if f["n"] < 0:
                    if stock.get(key, 0) < qty:
                        raise _Err("insufficient")
                    stock[key] -= qty
                    if stock[key] == 0:
                        del stock[key]
                else:
                    if (sku, f["lot"]) not in expiry:
                        raise _Err("unknown-lot")
                    stock[key] = stock.get(key, 0) + qty
        except _Err as e:
            result.errors.append((no, str(e)))
    result.errors.sort()
    result.stock = dict(stock)

    counted = {}
    for no, tokens in _lines(counts):
        try:
            if len(tokens) < 3:
                raise _Err("syntax")
            loc, sku = _check(LOC_RE, tokens[0]), _check(SKU_RE, tokens[1])
            parts = []
            for tok in tokens[2:]:
                m = CQTY_RE.fullmatch(tok)
                if not m:
                    raise _Err("syntax")
                parts.append((int(m[1]), m[2]))
            if sku not in catalogue:
                raise _Err("unknown-sku")
            total = sum(_eaches(catalogue, sku, n, unit) for n, unit in parts)
        except _Err as e:
            result.count_errors.append((no, str(e)))
            continue
        counted[(loc, sku)] = counted.get((loc, sku), 0) + total

    book = {}
    for (loc, sku, _lot), q in stock.items():
        book[(loc, sku)] = book.get((loc, sku), 0) + q
    for key in sorted(set(book) | set(counted)):
        b = book.get(key, 0)
        c = counted.get(key)
        result.variances.append(Variance(key[0], key[1], b, c, None if c is None else c - b))

    result.expired = sorted(
        (loc, sku, lot, expiry[(sku, lot)], q) for (loc, sku, lot), q in stock.items()
        if expiry[(sku, lot)] < as_of)
    result.expired.sort(key=lambda e: (e[3], e[0], e[1], e[2]))
    return result
