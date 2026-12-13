"""Cache-Control parsing."""

from .headers import split_list


def _unquote(value):
    if len(value) >= 2 and value[0] == value[-1] == '"':
        out = []
        escaped = False
        for ch in value[1:-1]:
            if escaped:
                out.append(ch)
                escaped = False
            elif ch == "\\":
                escaped = True
            else:
                out.append(ch)
        return "".join(out)
    return value


def parse_cache_control(headers):
    """Directives of every `Cache-Control` field in `headers`, as a dict.

    Names are lower-cased. A directive written with `=` maps to its value (quotes
    removed, surrounding whitespace stripped); one written without maps to None. When
    a directive occurs more than once, the first occurrence wins.
    """
    directives = {}
    for member in split_list(headers.get_all("Cache-Control")):
        name, sep, value = member.partition("=")
        name = name.strip().lower()
        if not name:
            continue
        directives.setdefault(name, _unquote(value.strip()) if sep else None)
    return directives


def delta_seconds(value):
    """The integer value of a delta-seconds string, or None if it is not one.

    Only non-empty strings of ASCII digits are valid (`"0"`, `"3600"`); a missing value
    (None), signs, spaces and fractions are not.
    """
    if not isinstance(value, str) or not value or not value.isascii() or not value.isdigit():
        return None
    return int(value)
