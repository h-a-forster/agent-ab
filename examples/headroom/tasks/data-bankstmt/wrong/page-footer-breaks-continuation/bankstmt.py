"""Parse the text export of a bank statement and check its running balance."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    line: int
    date: date
    description: str
    amount: Decimal
    balance: Decimal | None


@dataclass
class Statement:
    opening: Decimal | None = None
    closing: Decimal | None = None
    transactions: list = field(default_factory=list)
    errors: list = field(default_factory=list)


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MON = "(" + "|".join(MONTHS) + ")"
PAGE_RE = re.compile(r"\s*Page [0-9]+ of [0-9]+\s*")
PERIOD_RE = re.compile(rf"Period: ([0-9]{{2}}) {MON} ([0-9]{{4}}) to ([0-9]{{2}}) {MON} ([0-9]{{4}})")
AMOUNT = r"[0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2}|[0-9]+\.[0-9]{2}"
AMOUNT_RE = re.compile(rf"(?:{AMOUNT})")
BAL_RE = re.compile(rf"({AMOUNT})(-?)")
OPEN_RE = re.compile(r"(Opening|Closing) balance +(\S+)")
TXN_RE = re.compile(rf"([0-9]{{2}}) {MON} ")
TOKEN_RE = re.compile(r"\S+")


def _amount(tok, allow_minus):
    m = BAL_RE.fullmatch(tok)
    if not m or (m.group(2) and not allow_minus):
        return None
    if "," in m.group(1) and not re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{2}", m.group(1)):
        return None
    value = Decimal(m.group(1).replace(",", ""))
    return -value if m.group(2) else value


def _make_date(d, mon, y):
    try:
        return date(y, MONTHS.index(mon) + 1, d)
    except ValueError:
        return None


def _period(stripped):
    m = PERIOD_RE.fullmatch(stripped)
    if not m:
        return None
    start = _make_date(int(m[1]), m[2], int(m[3]))
    end = _make_date(int(m[4]), m[5], int(m[6]))
    if start is None or end is None or end < start:
        return None
    limit = _make_date(start.day, MONTHS[start.month - 1], start.year + 1) or date(start.year + 1, 3, 1)
    if not end < limit:
        return None
    return start, end


class _Bad(Exception):
    pass


def parse_statement(text):
    st = Statement()
    period = None
    anchors = None
    running = None
    chain = None  # None: no chain; ("ok", index) or ("dropped",)
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.expandtabs(8)
        stripped = line.strip()
        if not stripped:
            continue
        if PAGE_RE.fullmatch(line):
            chain = None
            continue
        p = _period(stripped)
        if p is not None:
            period = p
            chain = None
            continue
        if stripped.split() == ["Date", "Description", "Debit", "Credit", "Balance"]:
            anchors = {}
            for word in ("Debit", "Credit", "Balance"):
                m = re.search(rf"(?<!\S){word}(?!\S)", line)
                anchors[word] = m.end()
            chain = None
            continue
        m = OPEN_RE.fullmatch(stripped)
        if m and _amount(m.group(2), True) is not None:
            value = _amount(m.group(2), True)
            if m.group(1) == "Opening":
                if st.opening is not None:
                    st.errors.append((no, "opening"))
                else:
                    st.opening = value
                    running = value
            else:
                if running is None or value != running:
                    st.errors.append((no, "closing"))
                st.closing = value
            chain = None
            continue
        m = TXN_RE.match(line)
        if m:
            try:
                txn = _transaction(line, no, m, anchors, period, running)
            except _Bad as e:
                st.errors.append((no, str(e)))
                chain = ("dropped",)
                continue
            running += txn.amount
            if txn.balance is not None:
                if txn.balance != running:
                    st.errors.append((no, "balance"))
                running = txn.balance
            st.transactions.append(txn)
            chain = ("ok", len(st.transactions) - 1)
            continue
        if line.startswith(" ") and chain is not None:
            if chain[0] == "ok":
                t = st.transactions[chain[1]]
                extra = " ".join(line.split())
                desc = f"{t.description} {extra}" if t.description else extra
                st.transactions[chain[1]] = replace(t, description=desc)
            continue
        chain = None
    return st


def _transaction(line, no, m, anchors, period, running):
    tokens = [(t.group(), t.start(), t.end()) for t in TOKEN_RE.finditer(line)]
    amount_tokens = []
    for tok in reversed(tokens[2:]):
        if _amount(tok[0], True) is None:
            break
        amount_tokens.append(tok)
    amount_tokens.reverse()
    if anchors is None or not amount_tokens:
        raise _Bad("layout")
    cols = {}
    for tok, _start, end in amount_tokens:
        dist = sorted((abs(end - a), name) for name, a in anchors.items())
        if dist[0][0] == dist[1][0]:
            raise _Bad("layout")
        col = dist[0][1]
        if col in cols:
            raise _Bad("layout")
        if tok.endswith("-") and col != "Balance":
            raise _Bad("layout")
        cols[col] = _amount(tok, True)
    if ("Debit" in cols) == ("Credit" in cols):
        raise _Bad("amount")
    if period is None:
        raise _Bad("date")
    day, mon = int(m.group(1)), m.group(2)
    when = None
    for y in (period[0].year, period[1].year):
        d = _make_date(day, mon, y)
        if d is not None and period[0] <= d <= period[1]:
            when = d
            break
    if when is None:
        raise _Bad("date")
    if running is None:
        raise _Bad("opening")
    desc_end = amount_tokens[0][1]
    description = " ".join(line[m.end() - 1:desc_end].split())
    amount = cols["Credit"] if "Credit" in cols else -cols["Debit"]
    return Transaction(no, when, description, amount, cols.get("Balance"))
