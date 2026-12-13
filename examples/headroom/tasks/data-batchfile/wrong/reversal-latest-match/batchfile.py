"""Read and validate a fixed-width payment batch file."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Entry:
    line: int
    account: str
    name: str
    amount: Decimal
    value_date: date | None
    code: str
    reference: str


@dataclass
class Batch:
    batch_id: str | None
    date: date | None
    currency: str | None
    status: str
    entries: list = field(default_factory=list)
    errors: list = field(default_factory=list)


@dataclass
class ReadResult:
    batches: list = field(default_factory=list)
    errors: list = field(default_factory=list)


POS = {"{": 0, **{chr(ord("A") + i): i + 1 for i in range(9)}}
NEG = {"}": 0, **{chr(ord("J") + i): i + 1 for i in range(9)}}
ID_RE = re.compile(r"[A-Z0-9]{6}")
CUR_RE = re.compile(r"[A-Z]{3}")
DIGITS_RE = re.compile(r"[0-9]+")


def _date(s):
    if len(s) != 8 or not DIGITS_RE.fullmatch(s):
        return None
    try:
        return date(int(s[:4]), int(s[4:6]), int(s[6:]))
    except ValueError:
        return None


def _zoned(s):
    head, last = s[:-1], s[-1]
    if head and not DIGITS_RE.fullmatch(head):
        return None
    if last.isascii() and last.isdigit():
        sign, digit = 1, int(last)
    elif last in POS:
        sign, digit = 1, POS[last]
    elif last in NEG:
        sign, digit = -1, NEG[last]
    else:
        return None
    return sign * Decimal(int(head + str(digit))).scaleb(-2)


def _luhn_ok(account):
    total = 0
    for i, ch in enumerate(reversed(account[:9])):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - total % 10) % 10 == int(account[9])


class _Open:
    def __init__(self, batch, header_line):
        self.batch = batch
        self.header_line = header_line
        self.header_errors = []
        self.errors = []  # (line, code)
        self.details = []  # dicts for every D record
        self.any_detail_error = False


def _close(state, result, trailer_ok):
    b = state.batch
    errs = list(state.header_errors)
    if not trailer_ok:
        errs.append((state.header_line, "missing-trailer"))
    errs.extend(state.errors)
    b.errors = sorted(errs, key=lambda e: e[0])
    b.entries = [d["entry"] for d in state.details if d.get("entry") is not None and not d.get("reversed")]
    b.status = "accepted" if not b.errors else "rejected"


def read_file(text):
    result = ReadResult()
    open_ = None
    used_ids = set()
    for no, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        target = open_.errors if open_ else result.errors
        if len(raw) > 80:
            target.append((no, "length"))
            continue
        rec = raw.ljust(80)
        kind = rec[0]
        if kind not in "HDT":
            target.append((no, "type"))
            continue
        if kind == "H":
            if open_:
                _close(open_, result, trailer_ok=False)
            bdate = _date(rec[1:9])
            bid = rec[9:15] if ID_RE.fullmatch(rec[9:15]) else None
            cur = rec[15:18] if CUR_RE.fullmatch(rec[15:18]) else None
            batch = Batch(bid, bdate, cur, "rejected")
            result.batches.append(batch)
            open_ = _Open(batch, no)
            if bdate is None or bid is None or cur is None:
                open_.header_errors.append((no, "header"))
            if bid is not None:
                if bid in used_ids:
                    open_.header_errors.append((no, "duplicate-id"))
                used_ids.add(bid)
            continue
        if open_ is None:
            result.errors.append((no, "sequence"))
            continue
        if kind == "D":
            detail = {"line": no, "account": rec[1:11]}
            open_.details.append(detail)
            err = _detail(rec, no, open_, detail)
            if err:
                open_.errors.append((no, err))
                open_.any_detail_error = True
            continue
        # trailer
        count, hash_s, net_s = rec[1:7], rec[7:20], rec[20:35]
        net = _zoned(net_s)
        if not DIGITS_RE.fullmatch(count) or not DIGITS_RE.fullmatch(hash_s) or net is None:
            open_.errors.append((no, "trailer"))
        else:
            if int(count) != len(open_.details):
                open_.errors.append((no, "count"))
            if not open_.any_detail_error:
                if int(hash_s) != sum(int(d["account"]) for d in open_.details) % 10 ** 13:
                    open_.errors.append((no, "hash"))
                if net != sum((d["amount"] for d in open_.details), Decimal(0)):
                    open_.errors.append((no, "total"))
        _close(open_, result, trailer_ok=True)
        open_ = None
    if open_:
        _close(open_, result, trailer_ok=False)
    result.errors.sort(key=lambda e: e[0])
    return result


def _detail(rec, no, state, detail):
    account = rec[1:11]
    if not DIGITS_RE.fullmatch(account) or not _luhn_ok(account):
        return "account"
    name = rec[11:41].rstrip()
    if not name:
        return "name"
    amount = _zoned(rec[41:52])
    if amount is None or amount == 0:
        return "amount"
    detail["amount"] = amount
    vd_raw = rec[52:60]
    bdate = state.batch.date
    if vd_raw == " " * 8:
        value_date = bdate
    else:
        value_date = _date(vd_raw)
        if value_date is None or (bdate is not None and value_date < bdate):
            return "date"
    code = rec[60:62]
    if code not in ("CR", "DR", "RV"):
        return "code"
    if (code == "CR" and amount < 0) or (code == "DR" and amount > 0):
        return "sign"
    reference = rec[62:74].rstrip()
    if code == "RV":
        for other in reversed(state.details):
            e = other.get("entry")
            if (e is not None and not other.get("reversed") and reference and e.reference == reference
                    and e.account == account and e.amount == -amount):
                other["reversed"] = True
                return None
        return "reversal"
    detail["entry"] = Entry(no, account, name, amount, value_date, code, reference)
    return None
