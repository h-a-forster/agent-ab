"""File-name ordering. See the task description for the specification."""
from __future__ import annotations

import re
from functools import cmp_to_key


class SortError(ValueError):
    """Invalid name."""


_CHUNK = re.compile(r"[0-9]+|[^0-9]+")
_EXT = re.compile(r"[A-Za-z0-9]{1,5}\Z")
_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
_STRIP = str.maketrans("", "", " -_.")


def _lower(s):
    return s.translate(_LOWER)


def _primary(s):
    out = []
    for c in _CHUNK.findall(s):
        if c[0] in "0123456789":
            out.append((0, int(c)))
        else:
            t = _lower(c).translate(_STRIP)
            if t:
                out.append((1, t))
    return out


def _key(name):
    if not isinstance(name, str) or not name or name == "/" or "/" in name[:-1]:
        raise SortError(f"bad name {name!r}")
    is_dir = name.endswith("/")
    bare = name[:-1] if is_dir else name
    hidden = bare.startswith(".")
    if hidden:
        bare = bare[1:]
    stem, ext = bare, ""
    if not is_dir:
        i = bare.rfind(".")
        if i > 0 and _EXT.match(bare[i + 1:]):
            stem, ext = bare[:i], bare[i + 1:]
    group = (0 if is_dir else 2) + (1 if hidden else 0)
    digits = [-len(c) for c in _CHUNK.findall(bare) if c[0] in "0123456789"]
    return (group, _primary(stem), _primary(ext), digits, _lower(name), name)


def compare(a: str, b: str) -> int:
    ka, kb = _key(a), _key(b)
    return (ka > kb) - (ka < kb)


def sort_names(names: list[str]) -> list[str]:
    return sorted(names, key=_key)
