"""Time-of-use electricity billing. See the task description for the specification."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation


class TariffError(ValueError):
    """Invalid plan, readings or period."""


@dataclass(frozen=True)
class Bill:
    total_cents: int
    wh_by_band: dict[str, int]
    days_capped: list[int]
    unmetered_minutes: int
    minimum_applied: bool


DAY = 1440
_KEYS = {"bands", "standing", "weekend_rate", "free_wh", "daily_cap", "minimum_cents"}


def _int(v, what):
    if type(v) is not int or v < 0:
        raise TariffError(f"bad {what}")
    return v


def _dec(v, what):
    if not isinstance(v, str):
        raise TariffError(f"bad {what}")
    try:
        d = Decimal(v)
    except InvalidOperation:
        raise TariffError(f"bad {what}") from None
    if not d.is_finite() or d < 0:
        raise TariffError(f"bad {what}")
    return d


def _time(s, allow_24):
    if not isinstance(s, str) or len(s) != 5 or s[2] != ":" or not (s[:2] + s[3:]).isdigit() \
            or not s.isascii():
        raise TariffError("bad time")
    h, m = int(s[:2]), int(s[3:])
    if m > 59 or h > 24 or (h == 24 and (m != 0 or not allow_24)):
        raise TariffError("bad time")
    return h * 60 + m


def _parse_plan(plan):
    if not isinstance(plan, dict) or set(plan) - _KEYS or "bands" not in plan:
        raise TariffError("bad plan")
    bands = plan["bands"]
    if not isinstance(bands, list) or not bands:
        raise TariffError("bad bands")
    owner = [None] * DAY
    names, rates = [], {}
    for i, b in enumerate(bands):
        if not isinstance(b, dict) or set(b) != {"name", "from", "to", "rate"}:
            raise TariffError("bad band")
        name = b["name"]
        if not isinstance(name, str) or not name or name == "weekend" or name in rates:
            raise TariffError("bad band name")
        f, t = _time(b["from"], False), _time(b["to"], True)
        if f == t:
            raise TariffError("empty band")
        rates[name] = _dec(b["rate"], "rate")
        names.append(name)
        mins = range(f, t) if f < t else list(range(f, DAY)) + list(range(0, t))
        for m in mins:
            if owner[m] is not None:
                raise TariffError("overlap")
            owner[m] = name
    if None in owner:
        raise TariffError("gap")
    standing = _dec(plan.get("standing", "0"), "standing")
    wk = plan.get("weekend_rate")
    wk = None if wk is None else _dec(wk, "weekend_rate")
    free = _int(plan.get("free_wh", 0), "free_wh")
    cap = plan.get("daily_cap")
    cap = None if cap is None else _dec(cap, "daily_cap")
    minimum = _int(plan.get("minimum_cents", 0), "minimum_cents")
    return owner, names, rates, standing, wk, free, cap, minimum


def bill(plan: dict, readings: list[tuple[int, int, int]], days: int) -> Bill:
    if type(days) is not int or days < 1:
        raise TariffError("bad days")
    owner, names, rates, standing, wk, free, cap, minimum = _parse_plan(plan)
    if wk is not None:
        rates = dict(rates, weekend=wk)
    span = days * DAY
    rs = []
    for r in readings:
        if not isinstance(r, tuple) or len(r) != 3 or any(type(x) is not int for x in r):
            raise TariffError("bad reading")
        s, e, wh = r
        if not (0 <= s < e <= span) or wh < 0:
            raise TariffError("bad reading")
        rs.append(r)
    rs.sort()
    for a, b in zip(rs, rs[1:]):
        if b[0] < a[1]:
            raise TariffError("overlap")

    def band_at(t):
        d = t // DAY
        if wk is not None and d % 7 in (5, 6):
            return "weekend"
        return owner[t % DAY]

    pieces = []  # (start, day, band, wh)
    for s, e, wh in rs:
        runs = []
        t = s
        while t < e:
            d, b = t // DAY, band_at(t)
            u = t + 1
            while u < e and u // DAY == d and band_at(u) == b:
                u += 1
            runs.append([t, d, b, u - t])
            t = u
        M = e - s
        alloc = [wh * m // M for _, _, _, m in runs]
        left = wh - sum(alloc)
        order = sorted(range(len(runs)), key=lambda i: (-((wh * runs[i][3]) % M), i))
        for i in order[:left]:
            alloc[i] += 1
        for (t, d, b, _), a in zip(runs, alloc):
            pieces.append((t, d, b, a))
    pieces.sort()
    wh_by_band = {n: 0 for n in names}
    if wk is not None:
        wh_by_band["weekend"] = 0
    day_charge = {}
    remaining = free
    for t, d, b, a in pieces:
        wh_by_band[b] += a
        f = min(remaining, a)
        remaining -= f
        day_charge[d] = day_charge.get(d, Decimal(0)) + Decimal(a - f) / 1000 * rates[b]
    capped = []
    total = standing * len(day_charge)
    for d in sorted(day_charge):
        c = day_charge[d]
        if cap is not None and c > cap:
            c = cap
            capped.append(d)
        total += c
    cents = int(total.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    applied = cents < minimum
    if applied:
        cents = minimum
    unmetered = span - sum(e - s for s, e, _ in rs)
    return Bill(cents, wh_by_band, capped, unmetered, applied)
