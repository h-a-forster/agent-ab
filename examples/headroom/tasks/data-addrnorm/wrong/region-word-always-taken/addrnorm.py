"""Normalise free-form postal addresses."""
from __future__ import annotations

import re
from dataclasses import dataclass


class AddressError(ValueError):
    pass


@dataclass(frozen=True)
class Address:
    number: str
    street: str
    unit: str | None
    postcode: str
    city: str
    region: str


MARKERS = {"apt", "apt.", "unit", "flat", "suite"}
IDENT_RE = re.compile(r"[A-Za-z0-9]+")
NUM_RE = re.compile(r"([1-9][0-9]*)(?:-?([A-Za-z]))?")
RANGE_RE = re.compile(r"([1-9][0-9]*)-([1-9][0-9]*)")
PLAIN_RE = re.compile(r"[1-9][0-9]*")
POSTCODE_RE = re.compile(r"(?<![0-9A-Za-z])([1-9][0-9]{3}) ?([A-Za-z]{2})(?![0-9A-Za-z])")
ABBREV = {"st": "Street", "rd": "Road", "ave": "Avenue", "av": "Avenue", "ln": "Lane",
          "blvd": "Boulevard", "sq": "Square", "ct": "Court"}
LOWER = {"de", "van", "der", "op"}
REGIONS = [("NM", "Northmark", "12"), ("SV", "Southvale", "345"), ("WB", "Westerby", "67"),
           ("EH", "Eastholm", "89")]


def _parts(text):
    parts = [" ".join(p.split()) for p in re.split(r"[,\n\r]", text)]
    return [p for p in parts if p]


def _take_unit(tokens):
    """Return (unit or None, remaining tokens) for the first unit expression."""
    for i, tok in enumerate(tokens):
        if tok.lower() in MARKERS:
            if i + 1 >= len(tokens) or not IDENT_RE.fullmatch(tokens[i + 1]):
                raise AddressError("bad unit")
            return tokens[i + 1].upper(), tokens[:i] + tokens[i + 2:]
        if tok.startswith("#"):
            if not IDENT_RE.fullmatch(tok[1:]):
                raise AddressError("bad unit")
            return tok[1:].upper(), tokens[:i] + tokens[i + 1:]
    return None, tokens


def _number(tok):
    m = RANGE_RE.fullmatch(tok)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if b <= a:
            raise AddressError("bad range")
        return f"{a}-{b}"
    m = NUM_RE.fullmatch(tok)
    if m:
        return m.group(1) + (m.group(2) or "").upper()
    return None


def _case_word(word, first):
    if not first and word.lower() in LOWER:
        return word.lower()
    return "-".join(p[:1].upper() + p[1:].lower() for p in word.split("-"))


def _case(words):
    return " ".join(_case_word(w, i == 0) for i, w in enumerate(words))


def normalize(text):
    if not isinstance(text, str):
        raise AddressError("not a string")
    parts = _parts(text)
    if len(parts) not in (2, 3):
        raise AddressError("need 2 or 3 parts")
    unit = None
    if len(parts) == 3:
        unit, rest = _take_unit(parts[1].split(" "))
        if unit is None or rest:
            raise AddressError("bad unit line")
    found, tokens = _take_unit(parts[0].split(" "))
    if found is not None:
        if unit is not None:
            raise AddressError("two units")
        unit = found
        again, _ = _take_unit(tokens)
        if again is not None:
            raise AddressError("two units")

    if not tokens:
        raise AddressError("empty street line")
    first = _number(tokens[0])
    last = _number(tokens[-1]) if len(tokens) > 1 else None
    if first is not None and last is not None:
        raise AddressError("two numbers")
    if first is not None:
        number, words = first, tokens[1:]
    elif last is not None:
        number, words = last, tokens[:-1]
    elif (len(tokens) >= 2 and len(tokens[-1]) == 1 and tokens[-1].isascii() and tokens[-1].isalpha()
          and PLAIN_RE.fullmatch(tokens[-2])):
        number, words = tokens[-2] + tokens[-1].upper(), tokens[:-2]
    else:
        raise AddressError("no house number")
    if not words or not any(c.isalpha() for w in words for c in w):
        raise AddressError("no street name")
    words = list(words)
    key = words[-1][:-1] if words[-1].endswith(".") else words[-1]
    if key.lower() in ABBREV:
        words[-1] = ABBREV[key.lower()]
    if len(words) >= 2 and words[0].lower() in ("st", "st."):
        words[0] = "Saint"
    street = _case(words)

    loc = parts[-1]
    matches = list(POSTCODE_RE.finditer(loc))
    if len(matches) != 1:
        raise AddressError("need exactly one postcode")
    m = matches[0]
    letters = m.group(2).upper()
    if letters in ("SA", "SD", "SS"):
        raise AddressError("bad postcode letters")
    postcode = f"{m.group(1)} {letters}"
    region = next(r for r in REGIONS if m.group(1)[0] in r[2])
    rest = (loc[:m.start()] + " " + loc[m.end():]).split()
    if len(rest) >= 1:
        given = [r for r in REGIONS if rest[-1].lower() in (r[0].lower(), r[1].lower())]
        if given:
            if given[0] != region:
                raise AddressError("region does not match postcode")
            rest = rest[:-1]
    if not rest:
        raise AddressError("no city")
    return Address(number, street, unit, postcode, _case(rest), region[1])


def format_address(addr):
    first = f"{addr.street} {addr.number}"
    if addr.unit:
        first += f", Unit {addr.unit}"
    return f"{first}\n{addr.postcode} {addr.city}\n{addr.region}"


def dedupe(texts):
    groups = {}
    for i, text in enumerate(texts):
        try:
            addr = normalize(text)
        except AddressError:
            continue
        groups.setdefault(addr, []).append(i)
    return sorted((g for g in groups.values() if len(g) >= 2), key=lambda g: g[0])
