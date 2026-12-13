"""HTTP dates (IMF-fixdate only) as integer seconds since the Unix epoch.

Only the preferred format is understood: `Sun, 06 Nov 1994 08:49:37 GMT`. The two
obsolete formats are rejected like any other malformed date.
"""

import calendar
import time

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _digits(text, width):
    if len(text) != width or not text.isascii() or not text.isdigit():
        return None
    return int(text)


def parse_http_date(text):
    """Return the epoch seconds for an IMF-fixdate, or None if `text` is not one.

    Surrounding whitespace is ignored. The weekday must be spelled correctly but is
    not checked against the date.
    """
    if not isinstance(text, str):
        return None
    parts = text.strip().split(" ")
    if len(parts) != 6:
        return None
    day_name, day, month, year, clock, zone = parts
    if not day_name.endswith(",") or day_name[:-1] not in _DAYS or zone != "GMT":
        return None
    if month not in _MONTHS:
        return None
    day_n, year_n = _digits(day, 2), _digits(year, 4)
    pieces = clock.split(":")
    if day_n is None or year_n is None or len(pieces) != 3:
        return None
    hour, minute, second = (_digits(p, 2) for p in pieces)
    if hour is None or minute is None or second is None:
        return None
    month_n = _MONTHS.index(month) + 1
    if not 1 <= day_n <= calendar.monthrange(year_n, month_n)[1]:
        return None
    if hour > 23 or minute > 59 or second > 60:
        return None
    return calendar.timegm((year_n, month_n, day_n, hour, minute, min(second, 59), 0, 0, 0))


def format_http_date(seconds):
    """Format epoch seconds as an IMF-fixdate."""
    t = time.gmtime(int(seconds))
    return (f"{_DAYS[t.tm_wday]}, {t.tm_mday:02d} {_MONTHS[t.tm_mon - 1]} {t.tm_year:04d} "
            f"{t.tm_hour:02d}:{t.tm_min:02d}:{t.tm_sec:02d} GMT")
