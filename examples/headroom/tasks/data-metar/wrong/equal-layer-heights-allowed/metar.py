"""Decode simplified METAR weather reports."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal


class MetarError(ValueError):
    pass


@dataclass(frozen=True)
class Wind:
    direction: int | None
    speed: int
    gust: int | None
    variable: tuple[int, int] | None


@dataclass(frozen=True)
class Layer:
    cover: str
    height: int
    type: str | None


@dataclass(frozen=True)
class Observation:
    station: str
    time: datetime
    auto: bool
    corrected: bool
    wind: Wind | None
    visibility: int | None
    weather: tuple
    clouds: tuple
    ceiling: int | None
    temperature: int | None
    dew_point: int | None
    pressure: int | None
    category: str
    remarks: str | None


STATION_RE = re.compile(r"[A-Z]{4}")
TIME_RE = re.compile(r"([0-9]{2})([0-9]{2})([0-9]{2})Z")
WIND_RE = re.compile(r"([0-9]{3}|VRB)([0-9]{2,3})(?:G([0-9]{2,3}))?(KT|MPS)")
VAR_RE = re.compile(r"([0-9]{3})V([0-9]{3})")
VIS_M_RE = re.compile(r"[0-9]{4}")
SM_WHOLE_RE = re.compile(r"(M?)([0-9]{1,2})SM")
SM_FRAC_RE = re.compile(r"(M?)([0-9]{1,2})/([0-9]{1,2})SM")
SM_LEAD_RE = re.compile(r"(M?)([0-9]{1,2})")
SM_TAIL_RE = re.compile(r"([0-9]{1,2})/([0-9]{1,2})SM")
PHEN = "DZ|RA|SN|SG|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ|PO|SQ|FC|SS|DS"
WX_RE = re.compile(rf"(\+|-|VC)?(MI|BC|PR|DR|BL|SH|TS|FZ)?((?:{PHEN}){{0,3}})")
LAYER_RE = re.compile(r"(FEW|SCT|BKN|OVC)([0-9]{3})(CB|TCU)?")
VV_RE = re.compile(r"VV([0-9]{3})")
TEMP_RE = re.compile(r"(M?)([0-9]{2})/(?:(M?)([0-9]{2}))?")
PRES_RE = re.compile(r"([QA])([0-9]{4})")


def _round(x):
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _dir_ok(d):
    return d % 10 == 0 and 10 <= d <= 360


def _month_before(d):
    first = d.replace(day=1)
    return first - timedelta(days=1)


class _State:
    def __init__(self, received):
        self.received = received
        self.station = None
        self.time = None
        self.auto = self.corrected = False
        self.wind = None
        self.visibility = None
        self.cavok = False
        self.weather = []
        self.clouds = []
        self.sky_clear = False
        self.temperature = self.dew_point = None
        self.pressure = None
        self.remarks = None


def _g_type(st, toks, i):
    return 1 if toks[i] in ("METAR", "SPECI") else 0


def _g_station(st, toks, i):
    if STATION_RE.fullmatch(toks[i]):
        st.station = toks[i]
        return 1
    return 0


def _g_time(st, toks, i):
    m = TIME_RE.fullmatch(toks[i])
    if not m:
        return 0
    day, hh, mm = int(m[1]), int(m[2]), int(m[3])
    if hh > 23 or mm > 59:
        raise MetarError("bad time")
    rec = st.received
    base = rec if day <= rec.day else _month_before(rec)
    try:
        d = date(base.year, base.month, day)
    except ValueError:
        raise MetarError("day does not exist")
    st.time = datetime(d.year, d.month, d.day, hh, mm)
    return 1


def _g_autocor(st, toks, i):
    if toks[i] == "AUTO":
        st.auto = True
        return 1
    if toks[i] == "COR":
        st.corrected = True
        return 1
    return 0


def _g_wind(st, toks, i):
    m = WIND_RE.fullmatch(toks[i])
    if not m:
        return 0
    d_raw, speed, gust, unit = m.groups()
    speed_v = int(speed)
    gust_v = int(gust) if gust else None
    if d_raw == "VRB":
        direction = None
    else:
        direction = int(d_raw)
        if not (_dir_ok(direction) or (direction == 0 and speed_v == 0)):
            raise MetarError("bad wind direction")
    if gust_v is not None and gust_v <= speed_v:
        raise MetarError("gust not above speed")
    if unit == "MPS":
        f = Decimal("1.943844")
        speed_v = _round(Decimal(speed_v) * f)
        gust_v = None if gust_v is None else _round(Decimal(gust_v) * f)
    st.wind = Wind(direction, speed_v, gust_v, None)
    return 1


def _g_variable(st, toks, i):
    m = VAR_RE.fullmatch(toks[i])
    if not m or st.wind is None or st.last_group != "wind":
        return 0
    a, b = int(m[1]), int(m[2])
    if not _dir_ok(a) or not _dir_ok(b) or a == b:
        raise MetarError("bad variable wind")
    w = st.wind
    st.wind = Wind(w.direction, w.speed, w.gust, (a, b))
    return 1


def _g_visibility(st, toks, i):
    tok = toks[i]
    if tok == "CAVOK":
        st.visibility = 10000
        st.cavok = True
        return 1
    if VIS_M_RE.fullmatch(tok):
        st.visibility = 10000 if tok == "9999" else int(tok)
        return 1
    m = SM_WHOLE_RE.fullmatch(tok)
    if m:
        st.visibility = _round(Decimal(int(m[2])) * Decimal("1.609344") * 1000)
        return 1
    m = SM_FRAC_RE.fullmatch(tok)
    if m:
        st.visibility = _round(_frac(m[2], m[3]) * Decimal("1609.344"))
        return 1
    m = SM_LEAD_RE.fullmatch(tok)
    if m and i + 1 < len(toks):
        t = SM_TAIL_RE.fullmatch(toks[i + 1])
        if t:
            miles = Decimal(int(m[2])) + _frac(t[1], t[2])
            st.visibility = _round(miles * Decimal("1609.344"))
            return 2
    return 0


def _frac(n, d):
    n, d = int(n), int(d)
    if not 0 < n < d:
        raise MetarError("bad fraction")
    return Decimal(n) / Decimal(d)


def _g_weather(st, toks, i):
    if st.cavok or len(st.weather) >= 3:
        return 0
    m = WX_RE.fullmatch(toks[i])
    if not m or not toks[i]:
        return 0
    if not m[3] and m[2] != "TS":
        return 0
    st.weather.append(toks[i])
    return 1


def _g_clouds(st, toks, i):
    if st.cavok or st.sky_clear:
        return 0
    tok = toks[i]
    if tok in ("SKC", "NSC", "CLR", "NCD"):
        if st.clouds:
            return 0
        st.sky_clear = True
        return 1
    if st.clouds and st.clouds[0].cover == "VV":
        return 0
    m = VV_RE.fullmatch(tok)
    if m:
        if st.clouds:
            return 0
        st.clouds.append(Layer("VV", int(m[1]) * 100, None))
        return 1
    m = LAYER_RE.fullmatch(tok)
    if not m or len(st.clouds) >= 4:
        return 0
    height = int(m[2]) * 100
    if st.clouds and height < st.clouds[-1].height:
        raise MetarError("layers not increasing")
    st.clouds.append(Layer(m[1], height, m[3]))
    return 1


def _g_temp(st, toks, i):
    m = TEMP_RE.fullmatch(toks[i])
    if not m:
        return 0
    t = int(m[2]) * (-1 if m[1] else 1)
    dew = None if m[4] is None else int(m[4]) * (-1 if m[3] else 1)
    if dew is not None and dew > t:
        raise MetarError("dew point above temperature")
    st.temperature, st.dew_point = t, dew
    return 1


def _g_pressure(st, toks, i):
    m = PRES_RE.fullmatch(toks[i])
    if not m:
        return 0
    v = int(m[2])
    st.pressure = v if m[1] == "Q" else _round(Decimal(v) / 100 * Decimal("33.8639"))
    return 1


def _g_remarks(st, toks, i):
    if toks[i] in ("RMK", "NOSIG", "BECMG", "TEMPO"):
        st.remarks = " ".join(toks[i:])
        return len(toks) - i
    return 0


# (name, function, repeatable, required)
GROUPS = [("type", _g_type, False, False), ("station", _g_station, False, True),
          ("time", _g_time, False, True), ("autocor", _g_autocor, False, False),
          ("wind", _g_wind, False, False), ("variable", _g_variable, False, False),
          ("visibility", _g_visibility, False, False), ("weather", _g_weather, True, False),
          ("clouds", _g_clouds, True, False), ("temp", _g_temp, False, False),
          ("pressure", _g_pressure, False, False), ("remarks", _g_remarks, False, False)]


def decode(report, received):
    text = report.strip()
    if text.endswith("="):
        text = text[:-1].strip()
    toks = text.split()
    st = _State(received)
    st.last_group = None
    g = 0
    i = 0
    while i < len(toks):
        for k in range(g, len(GROUPS)):
            name, fn, repeat, required = GROUPS[k]
            used = fn(st, toks, i)
            if used:
                i += used
                st.last_group = name
                g = k if repeat else k + 1
                break
            if required:
                raise MetarError(f"missing {name}")
        else:
            raise MetarError(f"unexpected token {toks[i]!r}")
    if st.station is None or st.time is None:
        raise MetarError("missing station or time")

    ceiling = None
    for layer in st.clouds:
        if layer.cover in ("BKN", "OVC", "VV"):
            ceiling = layer.height
            break
    vis = st.visibility
    c = ceiling if ceiling is not None else float("inf")
    v = vis if vis is not None else float("inf")
    if c < 500 or v < 1600:
        cat = "LIFR"
    elif c < 1000 or v < 4800:
        cat = "IFR"
    elif c <= 3000 or v <= 8000:
        cat = "MVFR"
    else:
        cat = "VFR"
    return Observation(st.station, st.time, st.auto, st.corrected, st.wind, vis, tuple(st.weather),
                       tuple(st.clouds), ceiling, st.temperature, st.dew_point, st.pressure, cat, st.remarks)
