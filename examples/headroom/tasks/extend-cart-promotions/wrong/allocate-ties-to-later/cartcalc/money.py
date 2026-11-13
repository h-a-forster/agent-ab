"""Integer-cent money helpers. Amounts are always ints (cents); floats never appear."""

import re

_PRICE = re.compile(r"(\d+)(?:\.(\d{1,2}))?")


def parse_price(text):
    """"12.34" -> 1234, "5" -> 500, "0.5" -> 50. Anything else is a ValueError."""
    if not isinstance(text, str):
        raise TypeError(f"price must be a str, not {type(text).__name__}")
    m = _PRICE.fullmatch(text.strip())
    if not m:
        raise ValueError(f"bad price {text!r}")
    whole, frac = m.group(1), (m.group(2) or "").ljust(2, "0")
    return int(whole) * 100 + int(frac)


def format_cents(cents):
    """1234 -> "12.34", 5 -> "0.05", -250 -> "-2.50"."""
    if not isinstance(cents, int) or isinstance(cents, bool):
        raise TypeError("cents must be an int")
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"


def round_half_up(numerator, denominator):
    """numerator / denominator rounded to the nearest int, halves rounded up.

    Both arguments are ints, numerator >= 0 and denominator > 0.
    """
    if numerator < 0 or denominator <= 0:
        raise ValueError("round_half_up needs numerator >= 0 and denominator > 0")
    return (2 * numerator + denominator) // (2 * denominator)


def allocate(amount, weights):
    """Split `amount` cents over `weights` in proportion, by largest remainder.

    Each share starts as floor(amount * w / total); the cents left over go one each to the
    shares with the largest remainders (amount * w mod total), earlier positions first on ties.
    All zero weights give all-zero shares.
    """
    if (not isinstance(amount, int) or isinstance(amount, bool) or amount < 0
            or any(not isinstance(w, int) or isinstance(w, bool) or w < 0 for w in weights)):
        raise ValueError("allocate needs a non-negative int amount and weights")
    total = sum(weights)
    if total == 0:
        if amount:
            raise ValueError("cannot allocate a non-zero amount over zero weights")
        return [0] * len(weights)
    shares = [amount * w // total for w in weights]
    left = amount - sum(shares)
    order = sorted(range(len(weights)), key=lambda i: (-(amount * weights[i] % total), -i))
    for i in order[:left]:
        shares[i] += 1
    return shares
