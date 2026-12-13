"""Letter-grade scales."""

from .errors import InvalidValue
from .numbers import ZERO, to_decimal


class GradingScale:
    """An ordered list of ``(minimum percent, letter)`` cutoffs."""

    def __init__(self, cutoffs):
        pairs = []
        for item in cutoffs:
            try:
                cutoff, letter = item
            except (TypeError, ValueError):
                raise InvalidValue("each cutoff must be a (percent, letter) pair") from None
            if not isinstance(letter, str) or not letter:
                raise InvalidValue("letters must be non-empty strings")
            pairs.append((to_decimal(cutoff, "cutoff"), letter))
        if not pairs:
            raise InvalidValue("a scale needs at least one cutoff")
        for (high, _), (low, _) in zip(pairs, pairs[1:]):
            if not high > low:
                raise InvalidValue("cutoffs must be strictly descending")
        if pairs[-1][0] != ZERO:
            raise InvalidValue("the last cutoff must be 0")
        letters = [letter for _, letter in pairs]
        if len(set(letters)) != len(letters):
            raise InvalidValue("letters must be unique")
        self._cutoffs = tuple(pairs)

    @property
    def cutoffs(self):
        return list(self._cutoffs)

    @property
    def letters(self):
        return [letter for _, letter in self._cutoffs]

    def letter_for(self, percent):
        value = to_decimal(percent, "percent")
        if value < ZERO:
            raise InvalidValue("percent must not be negative")
        for cutoff, letter in self._cutoffs:
            if value >= cutoff:
                return letter
        raise AssertionError("unreachable: the last cutoff is 0")

    def __repr__(self):
        return f"GradingScale({[(str(c), l) for c, l in self._cutoffs]!r})"


DEFAULT_SCALE = GradingScale([
    (93, "A"), (90, "A-"), (87, "B+"), (83, "B"), (80, "B-"), (77, "C+"),
    (73, "C"), (70, "C-"), (67, "D+"), (63, "D"), (60, "D-"), (0, "F"),
])
