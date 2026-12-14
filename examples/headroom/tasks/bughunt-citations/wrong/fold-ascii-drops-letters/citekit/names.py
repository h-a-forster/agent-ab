"""Personal name parsing and formatting."""

from collections import namedtuple

from .errors import CitationError
from .folding import fold

SUFFIXES = frozenset({"Jr", "Sr", "II", "III", "IV"})

Name = namedtuple("Name", "given particle family suffix")
Name.__doc__ = "A parsed personal name; absent parts are empty strings."


def is_suffix(word):
    """True for a recognised generational suffix, with or without one trailing period."""
    if word.endswith("."):
        word = word[:-1]
    return word in SUFFIXES


def _is_particle(word):
    return word[:1].islower()


def _split_given_first(words):
    """``Given [particle ...] Family [Suffix]`` (no commas)."""
    suffix = ""
    if len(words) >= 3 and is_suffix(words[-1]):
        suffix = words[-1]
        words = words[:-1]
    family_at = len(words) - 1
    start = family_at
    while start - 1 >= 1 and _is_particle(words[start - 1]):
        start -= 1
    return Name(" ".join(words[:start]), " ".join(words[start:family_at]), words[family_at], suffix)


def _split_family_part(text):
    """``[particle ...] Family`` as written before the first comma."""
    words = text.split()
    k = 0
    while k < len(words) - 1 and _is_particle(words[k]):
        k += 1
    return " ".join(words[:k]), " ".join(words[k:])


def parse_name(text):
    """Parse one personal name. See README.md for the accepted forms."""
    if not isinstance(text, str):
        raise CitationError("name must be a string")
    parts = [" ".join(p.split()) for p in text.split(",")]
    if any(not p for p in parts):
        raise CitationError("empty name part")
    if len(parts) == 1:
        return _split_given_first(parts[0].split())
    if len(parts) == 2:
        first, second = parts
        if is_suffix(second):
            name = _split_given_first(first.split())
            if name.suffix:
                raise CitationError("duplicate suffix in name")
            return name._replace(suffix=second)
        particle, family = _split_family_part(first)
        return Name(second, particle, family, "")
    if len(parts) == 3:
        particle, family = _split_family_part(parts[0])
        return Name(parts[2], particle, family, parts[1])
    raise CitationError("too many commas in name")


def initials(given):
    """``"Martin Luther"`` -> ``"M. L."``, ``"Jean-Paul"`` -> ``"J.-P."``."""
    out = []
    for word in given.split():
        pieces = [p for p in word.split("-") if p]
        out.append("-".join(p[0].upper() + "." for p in pieces))
    return " ".join(out)


def surname(name):
    """Particle and family name as displayed: ``"van Gogh"``."""
    return f"{name.particle} {name.family}" if name.particle else name.family


def reference_name(name):
    """``"King, M. L., Jr."``, ``"van Gogh, V."``, ``"Plato"``."""
    out = surname(name)
    if name.given:
        out += ", " + initials(name.given)
    if name.suffix:
        out += ", " + name.suffix
    return out


def intext_name(name):
    """Name as used inside an in-text citation: particle and family only."""
    return surname(name)


def identity(name):
    """Two names with equal identity denote the same author (used for disambiguation)."""
    return (fold(name.family), fold(name.particle), fold(initials(name.given)), fold(name.suffix.rstrip(".")))


def sort_key(name):
    """Sort under the family name; the particle is ignored first, then breaks ties."""
    return (fold(name.family), fold(name.given), fold(name.particle), fold(name.suffix.rstrip(".")))
