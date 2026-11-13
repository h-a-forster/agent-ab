"""Destination zones and remote areas, keyed by 3-digit postal prefix."""

from bisect import bisect_right

from .errors import InvalidInput, UnknownZone


def postal_prefix(postal):
    """The first three digits of a 5-digit postal code, as an int."""
    if not isinstance(postal, str):
        raise InvalidInput("postal code must be a string")
    code = postal.strip()
    if len(code) != 5 or not code.isdigit():
        raise InvalidInput(f"postal code must be 5 digits: {postal!r}")
    return int(code[:3])


def _parse_prefix(text):
    if not isinstance(text, str) or len(text) != 3 or not text.isdigit():
        raise InvalidInput(f"prefix must be 3 digits: {text!r}")
    return int(text)


class _RangeTable:
    """Non-overlapping ``start..end`` prefix ranges, each carrying a value."""

    def __init__(self, rows):
        parsed = []
        for start, end, value in rows:
            lo, hi = _parse_prefix(start), _parse_prefix(end)
            if lo > hi:
                raise InvalidInput(f"range {start}-{end} is reversed")
            parsed.append((lo, hi, value))
        parsed.sort(key=lambda row: row[0])
        for (_, hi, _), (lo, _, _) in zip(parsed, parsed[1:]):
            if lo <= hi:
                raise InvalidInput("prefix ranges overlap")
        self._rows = parsed
        self._starts = [row[0] for row in parsed]

    def find(self, prefix):
        i = bisect_right(self._starts, prefix) - 1
        if i >= 0:
            lo, hi, value = self._rows[i]
            if lo <= prefix < hi:
                return value
        return None


class ZoneChart:
    """Zones for one origin.

    ``rows`` are ``(first_prefix, last_prefix, zone)``; ``remote`` are
    ``(first_prefix, last_prefix)`` ranges of remote-area destinations.
    """

    def __init__(self, rows, remote=()):
        checked = []
        for row in rows:
            start, end, zone = row
            if isinstance(zone, bool) or not isinstance(zone, int) or zone < 1:
                raise InvalidInput("zone must be a positive int")
            checked.append((start, end, zone))
        self._zones = _RangeTable(checked)
        self._remote = _RangeTable([(start, end, True) for start, end in remote])

    def zone_for(self, postal):
        prefix = postal_prefix(postal)
        zone = None
        for lo, hi, value in self._zones._rows:
            if lo <= prefix <= hi:
                zone = value
                break
        if zone is None:
            raise UnknownZone(postal)
        return zone

    def is_remote(self, postal):
        return self._remote.find(postal_prefix(postal)) is True
