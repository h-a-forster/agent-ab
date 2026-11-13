"""Merge log files written in three different formats into one timeline."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class Source:
    name: str
    text: str
    utc_offset: timedelta = timedelta(0)
    year: int = 2024


@dataclass(frozen=True)
class Record:
    ts: datetime  # aware, UTC
    level: str
    source: str
    component: str
    message: str
    line: int


LEVELS = ["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"]
ALIASES = {"WARNING": "WARN", "ERR": "ERROR", "CRITICAL": "FATAL"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PRI_LEVEL = ["FATAL", "FATAL", "FATAL", "ERROR", "WARN", "INFO", "INFO", "DEBUG"]

A_RE = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})[ T]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:[.,]([0-9]{1,6}))? +(\S+) +"
    r"\[([^\]]+)\](?: (.*))?", re.S)
B_RE = re.compile(
    r"<([0-9]{1,3})>([A-Z][a-z]{2}) ([ 0-9][0-9]) ([0-9]{2}):([0-9]{2}):([0-9]{2}) (\S+) "
    r"([^\s\[:]+)(?:\[[0-9]+\])?:(?: (.*))?", re.S)


def canon_level(name):
    if not isinstance(name, str):
        return None
    up = name.upper()
    up = ALIASES.get(up, up)
    return up if up in LEVELS else None


def split_lines(text):
    return re.split(r"\r\n|\n|\r", text)


class _Bad(Exception):
    pass


def _parse_a(line, offset):
    m = A_RE.fullmatch(line)
    if not m:
        raise _Bad
    y, mo, d, h, mi, s, frac, lvl, comp, msg = m.groups()
    level = canon_level(lvl)
    if level is None:
        raise _Bad
    micro = int((frac or "").ljust(6, "0") or 0)
    try:
        local = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s), micro)
    except ValueError:
        raise _Bad
    ts = (local - offset).replace(tzinfo=timezone.utc)
    return ts, level, comp, (msg or "").rstrip()


def _parse_c(line):
    try:
        obj = json.loads(line)
    except ValueError:
        raise _Bad
    if not isinstance(obj, dict):
        raise _Bad
    t = obj.get("t")
    if type(t) is not int:
        raise _Bad
    level = canon_level(obj.get("lvl"))
    msg = obj.get("msg")
    src = obj.get("src", "-")
    if level is None or not isinstance(msg, str) or not isinstance(src, str):
        raise _Bad
    try:
        ts = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=t)
    except OverflowError:
        raise _Bad
    return ts, level, src, msg


def merge(sources, min_level="TRACE"):
    floor = canon_level(min_level)
    if floor is None:
        raise ValueError(f"unknown level {min_level!r}")
    names = [s.name for s in sources]
    if len(set(names)) != len(names):
        raise ValueError("duplicate source name")
    collected = []  # (ts, source index, line, record)
    errors = []
    for idx, src in enumerate(sources):
        year = src.year
        prev_month = None
        current = None  # index into collected of last record, or None after error
        for no, line in enumerate(split_lines(src.text), 1):
            if not line.strip():
                continue
            first = line[0]
            try:
                if first in " \t":
                    if current is None:
                        raise _Bad
                    rec = collected[current][3]
                    collected[current] = collected[current][:3] + (
                        replace(rec, message=rec.message + "\n" + line.rstrip()),)
                    continue
                if first == "{":
                    ts, level, comp, msg = _parse_c(line)
                elif first == "<":
                    m = B_RE.fullmatch(line)
                    if not m:
                        raise _Bad
                    pri, mon, day, h, mi, s, _host, comp, msg = m.groups()
                    pri = int(pri)
                    if pri > 191 or mon not in MONTHS:
                        raise _Bad
                    month = MONTHS.index(mon) + 1
                    y = year + 1 if prev_month is not None and month < prev_month else year
                    try:
                        local = datetime(y, month, int(day.strip()), int(h), int(mi), int(s))
                    except ValueError:
                        raise _Bad
                    year, prev_month = y, month
                    ts = (local - src.utc_offset).replace(tzinfo=timezone.utc)
                    level, msg = PRI_LEVEL[pri % 8], (msg or "").rstrip()
                elif first.isascii() and first.isdigit():
                    ts, level, comp, msg = _parse_a(line, src.utc_offset)
                else:
                    raise _Bad
            except _Bad:
                errors.append((src.name, no))
                current = None
                continue
            collected.append((ts, idx, no, Record(ts, level, src.name, comp, msg, no)))
            current = len(collected) - 1
    collected.sort(key=lambda item: item[:3])
    kept = []
    seen = {}
    for *_, rec in collected:
        key = (rec.ts, rec.level, rec.component, rec.message)
        owners = seen.setdefault(key, set())
        if owners and rec.source not in owners:
            continue
        owners.add(rec.source)
        kept.append(rec)
    rank = LEVELS.index(floor)
    return [r for r in kept if LEVELS.index(r.level) >= rank], errors


def render(records):
    out = []
    for r in records:
        stamp = r.ts.strftime("%Y-%m-%dT%H:%M:%S") + f".{min(999, round(r.ts.microsecond / 1000)):03d}Z"
        first, *rest = r.message.split("\n")
        out.append(f"{stamp} {r.level:<5} {r.source}/{r.component}: {first}\n")
        out.extend(f"    | {line}\n" for line in rest)
    return "".join(out)
