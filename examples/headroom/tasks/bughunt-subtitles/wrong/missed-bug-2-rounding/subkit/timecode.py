"""Timestamps: integer milliseconds <-> ``HH:MM:SS,mmm`` / ``HH:MM:SS.mmm`` text."""

import re

_TIME = re.compile(r"^(?:(\d+):)?(\d{2}):(\d{2})(?:[.,](\d{1,3}))?$")


def parse_time(text: str) -> int:
    """Parse a timestamp into milliseconds (see README.md for the accepted forms)."""
    m = _TIME.match(text.strip())
    if not m:
        raise ValueError("bad timestamp: %r" % text)
    hours, minutes, seconds, frac = m.groups()
    minutes = int(minutes)
    seconds = int(seconds)
    if minutes > 59 or seconds > 59:
        raise ValueError("bad timestamp: %r" % text)
    ms = int(frac.ljust(3, "0")) if frac else 0
    return ((int(hours or 0) * 60 + minutes) * 60 + seconds) * 1000 + ms


def format_time(ms: int, sep: str = ",") -> str:
    """Format milliseconds as ``HH:MM:SS<sep>mmm`` (hours at least two digits)."""
    if not isinstance(ms, int) or isinstance(ms, bool):
        raise TypeError("ms must be an int")
    if ms < 0:
        raise ValueError("negative time")
    if sep not in (",", "."):
        raise ValueError("sep must be ',' or '.'")
    seconds, millis = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return "%02d:%02d:%02d%s%03d" % (hours, minutes, seconds, sep, millis)


def parse_timing(line: str):
    """Parse ``start --> end [rest]`` into ``(start_ms, end_ms, rest)``.

    ``rest`` is whatever follows the end timestamp, with runs of whitespace collapsed to one
    space and no leading or trailing whitespace.
    """
    left, arrow, right = line.partition("-->")
    if not arrow:
        raise ValueError("no '-->' in timing line: %r" % line)
    parts = right.split()
    if not parts:
        raise ValueError("no end time: %r" % line)
    return parse_time(left), parse_time(parts[0]), " ".join(parts[1:])
