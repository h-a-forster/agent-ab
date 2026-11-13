"""Normalise hand-typed phone numbers for calling code 293."""
from __future__ import annotations

import re
from dataclasses import dataclass


class PhoneError(ValueError):
    pass


@dataclass(frozen=True)
class Phone:
    e164: str | None
    kind: str
    national: str
    extension: str | None


EXT_RE = re.compile(r"(?:;ext=|\s?(?:ext\.|ext|x|#)\s*)([0-9]{1,6})$", re.IGNORECASE)
ALLOWED_RE = re.compile(r"\+?[0-9A-Za-z \-./()]*")
KEYPAD = {c: str(d) for d, letters in
          {2: "ABC", 3: "DEF", 4: "GHI", 5: "JKL", 6: "MNO", 7: "PQRS", 8: "TUV", 9: "WXYZ"}.items()
          for c in letters}
SEPARATORS = " -./()"


def _valid_area(area):
    if not isinstance(area, str) or not area.isascii() or not area.isdigit():
        return False
    return area == "2" or (len(area) == 2 and "30" <= area <= "59") or (len(area) == 3 and area[0] == "6")


def _area_len(nsn):
    return {"2": 1, "3": 2, "4": 2, "5": 2, "6": 3}.get(nsn[:1])


def _classify(nsn):
    if not nsn.isdigit():
        raise PhoneError("not digits")
    if len(nsn) == 9 and (nsn[0] == "7" or (nsn[0] == "8" and nsn[1] != "0")):
        return "mobile", f"0{nsn[:2]} {nsn[2:5]} {nsn[5:]}"
    if len(nsn) == 9 and nsn[:3] in ("800", "900"):
        return ("tollfree" if nsn[0] == "8" else "premium"), f"0{nsn[:3]} {nsn[3:6]} {nsn[6:]}"
    if len(nsn) == 8 and nsn[0] in "23456":
        n = _area_len(nsn)
        area, sub = nsn[:n], nsn[n:]
        if sub[0] in "01":
            raise PhoneError("subscriber starts with 0 or 1")
        if n == 1:
            return "geographic", f"0{area} {sub[:3]} {sub[3:]}"
        if n == 2:
            return "geographic", f"0{area} {sub[:3]} {sub[3:]}"
        return "geographic", f"0{area} {sub[:2]} {sub[2:]}"
    raise PhoneError("invalid number")


def normalize(raw, default_area=None):
    if default_area is not None and not _valid_area(default_area):
        raise ValueError(f"bad default area {default_area!r}")
    if not isinstance(raw, str):
        raise PhoneError("not a string")
    text = raw.strip()
    extension = None
    m = EXT_RE.search(text)
    if m:
        extension = m.group(1)
        text = text[:m.start()]
    if not ALLOWED_RE.fullmatch(text):
        raise PhoneError("bad characters")
    if text.startswith("+") and not (len(text) > 1 and text[1].isdigit()):
        raise PhoneError("bad +")
    if text.count("(") != text.count(")") or text.count("(") > 1:
        raise PhoneError("bad parentheses")
    paren = None
    if "(" in text:
        i, j = text.index("("), text.index(")")
        inner = text[i + 1:j]
        if j < i or not re.fullmatch(r"[0-9]{1,4}", inner):
            raise PhoneError("bad parentheses")
        paren = (i, inner)

    # Collapse to a list of (digit, from_letter) pairs, keeping the leading '+'.
    plus = text.startswith("+")
    chars = []
    for c in text[1:] if plus else text:
        if c in SEPARATORS:
            continue
        if c.isdigit():
            chars.append((c, False))
        else:
            chars.append((KEYPAD[c.upper()], True))
    digits = "".join(d for d, _ in chars)
    letters = [f for _, f in chars]

    if plus or digits.startswith("00"):
        start = 0 if plus else 2
        if digits[start:start + 3] != "293":
            raise PhoneError("foreign or bad country code")
        start += 3
        if paren is not None and paren[1] == "0":
            before = re.sub(r"[ \-./]", "", text[:paren[0]])
            if before in ("+293", "00293") and digits[start:start + 1] == "0":
                start += 1
        nsn, from_letter = digits[start:], letters[start:]
    elif digits.startswith("0"):
        nsn, from_letter = digits[1:], letters[1:]
    elif len(digits) == 3 and digits[0] == "1" and not any(letters):
        if extension is not None:
            raise PhoneError("short code with extension")
        return Phone(None, "short", digits, None)
    else:
        if default_area is None:
            raise PhoneError("local number without default area")
        sub_len = 8 - len(default_area)
        if len(digits) != sub_len:
            raise PhoneError("bad local number length")
        nsn, from_letter = default_area + digits, [False] * len(default_area) + letters

    if nsn[:3] in ("800", "900") and len(nsn) > 9 and all(from_letter[9:]):
        nsn, from_letter = nsn[:9], from_letter[:9]
    kind, national = _classify(nsn)
    if any(from_letter) and kind not in ("tollfree", "premium"):
        raise PhoneError("letters in a non-vanity number")
    return Phone("+293" + nsn, kind, national, extension)


def dedupe(raws, default_area=None):
    groups = {}
    invalid = []
    for i, raw in enumerate(raws):
        try:
            phone = normalize(raw, default_area)
        except PhoneError:
            invalid.append(i)
            continue
        groups.setdefault((phone.e164, phone.national, phone.extension), []).append(i)
    return sorted((g for g in groups.values() if len(g) >= 2), key=lambda g: g[0]), invalid
