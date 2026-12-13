"""Uniform-price multi-unit auction. See the task description for the specification."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal


class AuctionError(ValueError):
    """Malformed bids or arguments."""


@dataclass(frozen=True)
class Result:
    allocations: list[tuple[str, int]]
    clearing_price: Decimal | None
    unsold: int
    payments: dict[str, Decimal]


_PRICE = re.compile(r"[0-9]+(\.[0-9]{1,2})?\Z")
_BIDDER = re.compile(r"[a-z]+\Z")
_POS = re.compile(r"[0-9]+\Z")


def _price(s):
    if not isinstance(s, str) or not _PRICE.match(s):
        raise AuctionError(f"bad price {s!r}")
    return Decimal(s)


def _pos(s):
    if not _POS.match(s) or int(s) < 1:
        raise AuctionError(f"bad number {s!r}")
    return int(s)


def clear(text: str, units: int, reserve: str = "0") -> Result:
    if type(units) is not int or units < 0:
        raise AuctionError("bad units")
    res = _price(reserve)
    bids = []  # (seq, bidder, qty, price, price_text, min)
    seen = set()
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tok = line.split()
        if len(tok) not in (2, 3) or not _BIDDER.match(tok[0]) or tok[1].count("@") != 1:
            raise AuctionError(f"bad bid {line!r}")
        q, p = tok[1].split("@")
        qty, price = _pos(q), _price(p)
        mn = 1
        if len(tok) == 3:
            if not tok[2].startswith("min="):
                raise AuctionError(f"bad bid {line!r}")
            mn = _pos(tok[2][4:])
            if mn > qty:
                raise AuctionError("min above qty")
        if (tok[0], price) in seen:
            raise AuctionError("duplicate price for bidder")
        seen.add((tok[0], price))
        bids.append((len(bids), tok[0], qty, price, p, mn))

    live = [b for b in bids if b[3] >= res]
    levels = sorted({b[3] for b in live}, reverse=True)
    got = {}
    R = units
    for lv in levels:
        if R == 0:
            break
        play = [b for b in live if b[3] == lv]
        removed = False
        while True:
            D = sum(b[2] for b in play)
            if D <= R:
                for b in play:
                    got[b[0]] = b[2]
                R = 0 if removed else R - D
                break
            share = {b[0]: R * b[2] // D for b in play}
            left = R - sum(share.values())
            order = sorted(play, key=lambda b: (-((R * b[2]) % D), b[0]))
            for b in order[:left]:
                share[b[0]] += 1
            out = [b for b in play if 0 < share[b[0]] < b[5]]
            if out:
                play = [b for b in play if b not in out]
                removed = True
                continue
            for b in play:
                if share[b[0]]:
                    got[b[0]] = share[b[0]]
            R = 0
            break
    totals = {}
    for b in bids:
        if got.get(b[0]):
            totals[b[1]] = totals.get(b[1], 0) + got[b[0]]
    winners = [b for b in bids if got.get(b[0])]
    price = None
    if winners:
        low = min(winners, key=lambda b: b[3])
        price = Decimal(low[4])
    allocations = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))
    payments = {k: v * price for k, v in allocations} if price is not None else {}
    return Result(allocations, price, units - sum(totals.values()), payments)
