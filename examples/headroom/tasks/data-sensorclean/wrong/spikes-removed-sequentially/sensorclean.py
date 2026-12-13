"""Clean raw sensor readings and aggregate them into time buckets."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Bucket:
    start: datetime  # aware, UTC
    value: Decimal | None
    flag: str  # "m" measured, "i" interpolated, "-" missing


@dataclass
class Report:
    series: dict[str, list[Bucket]] = field(default_factory=dict)
    rejected: list[tuple[int, str]] = field(default_factory=list)


SENSOR_RE = re.compile(r"[THP][0-9A-Za-z]+")
AT_RE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})"
                   r"(?:(Z)|([+-])([0-9]{2}):([0-9]{2}))")
VALUE_RE = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
UNITS = {
    "T": {"C": lambda v: v, "F": lambda v: (v - 32) * 5 / 9, "K": lambda v: v - Decimal("273.15")},
    "H": {"%": lambda v: v},
    "P": {"hPa": lambda v: v, "kPa": lambda v: v * 10, "mmHg": lambda v: v * Decimal("1.333224")},
}
RANGES = {"T": (Decimal(-60), Decimal(60)), "H": (Decimal(0), Decimal(100)),
          "P": (Decimal(870), Decimal(1085))}
LIMITS = {"T": Decimal(5), "H": Decimal(10), "P": Decimal(8)}
TENTH = Decimal("0.1")


def _round(v):
    return v.quantize(TENTH, rounding=ROUND_HALF_UP)


def _parse_at(text):
    m = AT_RE.fullmatch(text)
    if not m:
        return None
    y, mo, d, h, mi, s, z, sign, oh, om = m.groups()
    try:
        if z:
            tz = timezone.utc
        else:
            off = timedelta(hours=int(oh), minutes=int(om))
            tz = timezone(-off if sign == "-" else off)
        return datetime(int(y), int(mo), int(d), int(h), int(mi), int(s), tzinfo=tz).astimezone(timezone.utc)
    except ValueError:
        return None


def _parse_line(line):
    fields = {}
    for tok in line.split():
        if tok.strip(" \t") != tok:
            return None
        key, eq, val = tok.partition("=")
        if not eq or not key or not val or key in fields:
            return None
        fields[key] = val
    if not {"sensor", "at", "value", "unit"} <= fields.keys():
        return None
    sensor = fields["sensor"]
    if not SENSOR_RE.fullmatch(sensor) or not VALUE_RE.fullmatch(fields["value"]):
        return None
    at = _parse_at(fields["at"])
    if at is None:
        return None
    return sensor, at, Decimal(fields["value"]), fields["unit"]


def process(text, start, end, bucket=timedelta(hours=1), max_gap=2):
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        raise ValueError("start and end must be datetimes")
    if start.utcoffset() is None or end.utcoffset() is None:
        raise ValueError("start and end must be aware")
    if not isinstance(bucket, timedelta) or bucket <= timedelta(0):
        raise ValueError("bucket must be positive")
    if end <= start or (end - start) % bucket:
        raise ValueError("window must be a positive multiple of bucket")
    if not isinstance(max_gap, int) or max_gap < 0:
        raise ValueError("max_gap must be >= 0")

    rejected = []
    groups = {}  # (sensor, at) -> list of (line, value)
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parsed = _parse_line(line)
        if parsed is None:
            rejected.append((no, "syntax"))
            continue
        sensor, at, value, unit = parsed
        kind = sensor[0]
        conv = UNITS[kind].get(unit)
        if conv is None:
            rejected.append((no, "unit"))
            continue
        value = conv(value)
        lo, hi = RANGES[kind]
        if not lo <= value <= hi:
            rejected.append((no, "range"))
            continue
        groups.setdefault((sensor, at), []).append((no, value))

    per_sensor = {}
    for (sensor, at), items in groups.items():
        if all(v == items[0][1] for _, v in items):
            per_sensor.setdefault(sensor, []).append((at, items[0][1]))
        else:
            rejected.extend((no, "conflict") for no, _ in items)

    accepted = {}
    for sensor, series in per_sensor.items():
        series.sort(key=lambda item: item[0])
        limit = LIMITS[sensor[0]]
        spikes = set()
        prev = 0
        for i in range(1, len(series) - 1):
            d1 = series[i][1] - series[prev][1]
            d2 = series[i][1] - series[i + 1][1]
            if abs(d1) > limit and abs(d2) > limit and (d1 > 0) == (d2 > 0):
                spikes.add(i)
            else:
                prev = i
        accepted[sensor] = [r for i, r in enumerate(series) if i not in spikes]
        lines = {}
        for (s, at), items in groups.items():
            if s == sensor:
                lines[at] = items[0][0]
        rejected.extend((lines[series[i][0]], "spike") for i in spikes)

    n = (end - start) // bucket
    start_utc = start.astimezone(timezone.utc)
    report = Report()
    for sensor in sorted(accepted):
        sums = [[] for _ in range(n)]
        for at, value in accepted[sensor]:
            if start <= at < end:
                sums[(at - start) // bucket].append(value)
        if not any(sums):
            continue
        out = []
        for k in range(n):
            vals = sums[k]
            b0 = start_utc + k * bucket
            if vals:
                out.append(Bucket(b0, _round(sum(vals, Decimal(0)) / len(vals)), "m"))
            else:
                out.append(Bucket(b0, None, "-"))
        k = 0
        while k < n:
            if out[k].flag != "-":
                k += 1
                continue
            j = k
            while j < n and out[j].flag == "-":
                j += 1
            gap = j - k
            if k > 0 and j < n and gap <= max_gap:
                a, b = out[k - 1].value, out[j].value
                for i in range(1, gap + 1):
                    out[k + i - 1] = Bucket(out[k + i - 1].start, _round(a + (b - a) * i / (gap + 1)), "i")
            k = j
        report.series[sensor] = out
    report.rejected = sorted(rejected)
    return report
