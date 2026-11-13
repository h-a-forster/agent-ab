"""Turn a GPS receiver log into cleaned track points and segments."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta


@dataclass(frozen=True)
class Point:
    time: datetime
    lat: float
    lon: float
    speed: float | None = None
    course: float | None = None
    alt: float | None = None
    sats: int | None = None
    hdop: float | None = None


@dataclass(frozen=True)
class Segment:
    start: datetime
    end: datetime
    points: int
    distance: float


@dataclass
class Track:
    points: list = field(default_factory=list)
    segments: list = field(default_factory=list)
    errors: list = field(default_factory=list)


SENTENCE_RE = re.compile(r"\$([^*]*)\*([0-9A-Fa-f]{2})")
TIME_RE = re.compile(r"([0-9]{2})([0-9]{2})([0-9]{2})(?:\.([0-9]{1,3}))?")
LAT_RE = re.compile(r"([0-9]{2})([0-9]{2}\.[0-9]+)")
LON_RE = re.compile(r"([0-9]{3})([0-9]{2}\.[0-9]+)")
NUM_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?")
ALT_RE = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
DATE_RE = re.compile(r"([0-9]{2})([0-9]{2})([0-9]{2})")
R = 6371000.0


class _Err(Exception):
    pass


def _time(s):
    m = TIME_RE.fullmatch(s)
    if not m:
        raise _Err("syntax")
    try:
        return time(int(m[1]), int(m[2]), int(m[3]), int((m[4] or "").ljust(3, "0") or 0) * 1000)
    except ValueError:
        raise _Err("syntax")


def _coord(value, hemi, regex, limit, pos, neg):
    m = regex.fullmatch(value)
    if not m or hemi not in (pos, neg):
        raise _Err("syntax")
    deg, minutes = int(m[1]), float(m[2])
    if minutes >= 60:
        raise _Err("syntax")
    total = deg + minutes / 60
    if total > limit:
        raise _Err("syntax")
    return -total if hemi == neg else total


def _opt_num(s):
    if s == "":
        return None
    if not NUM_RE.fullmatch(s):
        raise _Err("syntax")
    return float(s)


def _num(s, regex=NUM_RE):
    if not regex.fullmatch(s):
        raise _Err("syntax")
    return float(s)


def _haversine(a, b):
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def parse_track(text):
    track = Track()
    current_rmc = None  # (date, time)
    fixes = []  # (line, timestamp, fields)
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        try:
            m = SENTENCE_RE.fullmatch(line)
            if not m:
                raise _Err("syntax")
            body = m[1]
            cs = 0
            for ch in body:
                cs ^= ord(ch)
            if cs != int(m[2], 16):
                raise _Err("checksum")
            f = body.split(",")
            if f[0] not in ("GPRMC", "GPGGA"):
                continue
            if len(f) != 10:
                raise _Err("syntax")
            if f[0] == "GPRMC":
                t = _time(f[1])
                if f[2] not in ("A", "V"):
                    raise _Err("syntax")
                lat = _coord(f[3], f[4], LAT_RE, 90, "N", "S")
                lon = _coord(f[5], f[6], LON_RE, 180, "E", "W")
                speed, course = _opt_num(f[7]), _opt_num(f[8])
                dm = DATE_RE.fullmatch(f[9])
                if not dm:
                    raise _Err("syntax")
                try:
                    d = date(2000 + int(dm[3]), int(dm[2]), int(dm[1]))
                except ValueError:
                    raise _Err("syntax")
                if f[2] == "V":
                    continue
                current_rmc = (d, t)
                fixes.append((no, datetime.combine(d, t), dict(lat=lat, lon=lon, speed=speed, course=course)))
            else:
                t = _time(f[1])
                lat = _coord(f[2], f[3], LAT_RE, 90, "N", "S")
                lon = _coord(f[4], f[5], LON_RE, 180, "E", "W")
                if not re.fullmatch(r"[0-8]", f[6]) or not re.fullmatch(r"[0-9]{1,2}", f[7]):
                    raise _Err("syntax")
                fix, sats = int(f[6]), int(f[7])
                hdop, alt = _num(f[8]), _num(f[9], ALT_RE)
                if fix == 0:
                    continue
                if sats < 4 or hdop > 5.0:
                    raise _Err("quality")
                if current_rmc is None:
                    raise _Err("nodate")
                d = current_rmc[0] + (timedelta(days=1) if t < current_rmc[1] else timedelta(0))
                fixes.append((no, datetime.combine(d, t), dict(lat=lat, lon=lon, alt=alt, sats=sats, hdop=hdop)))
        except _Err as e:
            track.errors.append((no, str(e)))

    points = {}  # timestamp -> [line, Point]
    order = []
    for no, ts, fields in fixes:
        if ts in points:
            entry = points[ts]
            p = entry[1]
            updates = {k: v for k, v in fields.items() if k not in ("lat", "lon") and getattr(p, k) is None}
            entry[1] = replace(p, **updates)
        else:
            points[ts] = [no, Point(ts, **fields)]
            order.append(ts)

    kept = []
    previous = None  # last point that passed the order check, kept or not
    for ts in order:
        no, p = points[ts]
        if kept:
            if p.time <= kept[-1].time:
                track.errors.append((no, "order"))
                continue
            seconds = (p.time - previous.time).total_seconds()
            jump = _haversine(previous, p) / seconds * 3.6 > 250
            previous = p
            if jump:
                track.errors.append((no, "jump"))
                continue
        previous = p
        kept.append(p)
    track.points = kept

    seg = None
    for i, p in enumerate(kept):
        if seg is None or (p.time - kept[i - 1].time).total_seconds() > 60:
            if seg:
                track.segments.append(Segment(*seg))
            seg = [p.time, p.time, 1, 0.0]
        else:
            seg[1] = p.time
            seg[2] += 1
            seg[3] += _haversine(kept[i - 1], p)
    if seg:
        track.segments.append(Segment(*seg))
    track.errors.sort(key=lambda e: e[0])
    return track
