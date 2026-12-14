"""Page ranges."""

import re

from .errors import CitationError

EN_DASH = "\u2013"
_SEP = re.compile(r"\s*(?:--|-|\u2013)\s*")


def _split(text):
    if not isinstance(text, str) or not text.strip():
        raise CitationError("empty page range")
    parts = _SEP.split(text.strip())
    if len(parts) == 1:
        return parts[0], None
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise CitationError(f"bad page range {text!r}")
    return parts[0], parts[1]


def expand(first, second):
    """Smallest number >= ``first`` whose last ``len(second)`` digits are ``second``.

    Only used when ``second`` has fewer digits than ``first``.
    """
    candidate = int(first[: len(first) - len(second)] + second)
    if candidate < int(first):
        candidate += 10 ** len(second)
    return candidate


def numeric_range(text):
    """``(first, last)`` as ints for a numeric range or single page, ``None`` otherwise."""
    first, second = _split(text)
    if not first.isdigit() or (second is not None and not second.isdigit()):
        return None
    lo = int(first)
    if second is None:
        return lo, lo
    if len(second) < len(first):
        hi = expand(first, second)
    else:
        hi = int(second)
    if hi < lo:
        raise CitationError(f"descending page range {text!r}")
    return lo, hi


def _compact_second(lo, hi):
    if lo < 100 or lo % 100 == 0:
        return str(hi)
    a, b = str(lo), str(hi)
    if len(a) != len(b):
        return b
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    keep = max(len(b) - i, 2)
    return b[-keep:]


def format_pages(text, style="full"):
    """Format a page range; ``style`` is ``"full"`` or ``"compact"`` (see README.md)."""
    if style not in ("full", "compact"):
        raise CitationError(f"unknown page style {style!r}")
    first, second = _split(text)
    rng = numeric_range(text)
    if rng is None:
        return first if second is None else first + EN_DASH + second
    lo, hi = rng
    if lo == hi:
        return str(lo)
    if style == "full":
        return f"{lo}{EN_DASH}{hi}"
    return f"{lo}{EN_DASH}{_compact_second(lo, hi)}"


def page_count(text):
    """Number of pages in a numeric range (inclusive), ``None`` for non-numeric pages."""
    rng = numeric_range(text)
    if rng is None:
        return None
    return rng[1] - rng[0] + 1


def is_range(text):
    """True when the text holds two parts separated by a dash."""
    return _split(text)[1] is not None
