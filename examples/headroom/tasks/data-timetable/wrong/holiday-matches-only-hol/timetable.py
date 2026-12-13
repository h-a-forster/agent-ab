"""Read a printed bus timetable and answer questions about it."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta


class TimetableError(ValueError):
    pass


@dataclass(frozen=True)
class Departure:
    time: datetime
    trip: int
    destination: str


@dataclass(frozen=True)
class Connection:
    trip: int
    depart: datetime
    arrive: datetime


DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
TRIP_RE = re.compile(r"([0-9]+)([a-z]*)")
TIME_RE = re.compile(r"([0-9]{2}):([0-9]{2})")


@dataclass
class _Trip:
    number: int
    notes: list  # list of (include, exclude) where each is (set of weekday ints, hol bool)
    stops: list  # list of (stop name, arr minutes, dep minutes)


@dataclass
class Timetable:
    stops: list
    trips: list


def _err(msg):
    raise TimetableError(msg)


def _parse_list(text):
    days, hol = set(), False
    for item in text.split(","):
        if item == "Hol":
            hol = True
        elif item == "daily":
            days.update(range(7))
        elif item in DAYS:
            days.add(DAYS.index(item))
        elif "-" in item and item.count("-") == 1:
            a, b = item.split("-")
            if a not in DAYS or b not in DAYS:
                _err(f"bad range {item!r}")
            i, j = DAYS.index(a), DAYS.index(b)
            while True:
                days.add(i)
                if i == j:
                    break
                i = (i + 1) % 7
        else:
            _err(f"bad day item {item!r}")
    return days, hol


def _time(tok):
    m = TIME_RE.fullmatch(tok)
    if not m:
        _err(f"bad time {tok!r}")
    h, mi = int(m[1]), int(m[2])
    if h > 47 or mi > 59:
        _err(f"bad time {tok!r}")
    return h * 60 + mi


def parse(text):
    notes = {}
    codes = None
    rows = []
    for raw in text.splitlines():
        tokens = raw.split("#", 1)[0].split()
        if not tokens:
            continue
        if tokens[0] == "NOTE":
            if codes is not None:
                _err("NOTE after TRIPS")
            if len(tokens) not in (3, 5):
                _err("bad NOTE")
            letter = tokens[1]
            if not (len(letter) == 1 and "a" <= letter <= "z") or letter in notes:
                _err("bad note letter")
            include = _parse_list(tokens[2])
            exclude = (set(), False)
            if len(tokens) == 5:
                if tokens[3] != "except":
                    _err("bad NOTE")
                exclude = _parse_list(tokens[4])
            notes[letter] = (include, exclude)
        elif tokens[0] == "TRIPS":
            if codes is not None:
                _err("second TRIPS")
            if len(tokens) < 2:
                _err("no trips")
            codes = []
            for tok in tokens[1:]:
                m = TRIP_RE.fullmatch(tok)
                if not m or not m[1].isascii():
                    _err(f"bad trip code {tok!r}")
                letters = m[2]
                if len(set(letters)) != len(letters) or any(c not in notes for c in letters):
                    _err(f"bad notes on {tok!r}")
                codes.append((int(m[1]), [notes[c] for c in letters]))
            if len({n for n, _ in codes}) != len(codes):
                _err("duplicate trip number")
        else:
            if codes is None:
                _err("stop row before TRIPS")
            rows.append(tokens)
    if codes is None or not rows:
        _err("missing TRIPS or stop rows")
    n = len(codes)
    trips = [_Trip(num, ns, []) for num, ns in codes]
    stops = []
    for tokens in rows:
        if len(tokens) < n + 1:
            _err("short row")
        name = " ".join(tokens[:-n])
        if name in stops:
            _err("duplicate stop")
        stops.append(name)
        for trip, cell in zip(trips, tokens[-n:]):
            if cell == "-":
                continue
            if "/" in cell:
                a, _, d = cell.partition("/")
                arr, dep = _time(a), _time(d)
            else:
                arr = dep = _time(cell)
            trip.stops.append((name, arr, dep))
    for trip in trips:
        if len(trip.stops) < 2:
            _err("trip serves fewer than two stops")
        prev = None
        fixed = []
        for name, arr, dep in trip.stops:
            if dep < arr:
                _err("departure before arrival")
            if prev is not None:
                while arr < prev:
                    arr += 1440
                    dep += 1440
            fixed.append((name, arr, dep))
            prev = dep
        trip.stops = fixed
    return Timetable(stops, trips)


def _matches(d, lst, holidays):
    days, hol = lst
    if d in holidays:
        return hol
    return d.weekday() in days


def _runs(trip, d, holidays):
    return all(_matches(d, inc, holidays) and not _matches(d, exc, holidays) for inc, exc in trip.notes)


def _at(d, minutes):
    return datetime(d.year, d.month, d.day) + timedelta(minutes=minutes)


def departures(tt, stop, day, holidays=frozenset()):
    if stop not in tt.stops:
        raise KeyError(stop)
    out = []
    for service in (day - timedelta(days=1), day):
        for trip in tt.trips:
            if not _runs(trip, service, holidays):
                continue
            dest = trip.stops[-1][0]
            for name, _arr, dep in trip.stops[:-1]:
                if name == stop:
                    when = _at(service, dep)
                    if when.date() == day:
                        out.append(Departure(when, trip.number, dest))
    out.sort(key=lambda d: (d.time, d.trip))
    return out


def connections(tt, origin, dest, day, holidays=frozenset()):
    if origin not in tt.stops:
        raise KeyError(origin)
    if dest not in tt.stops:
        raise KeyError(dest)
    out = []
    for trip in tt.trips:
        if not _runs(trip, day, holidays):
            continue
        names = [s[0] for s in trip.stops]
        if origin in names and dest in names and names.index(origin) < names.index(dest):
            dep = trip.stops[names.index(origin)][2]
            arr = trip.stops[names.index(dest)][1]
            out.append(Connection(trip.number, _at(day, dep), _at(day, arr)))
    out.sort(key=lambda c: c.trip)
    out.sort(key=lambda c: c.depart, reverse=True)
    out.sort(key=lambda c: c.arrive)
    return out
