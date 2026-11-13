"""The cue model and text helpers shared by the formats and the editing tools."""

import re
from dataclasses import dataclass
from fractions import Fraction

_TAG = re.compile(r"</?[A-Za-z][^<>]*>")


@dataclass(frozen=True)
class Cue:
    """One subtitle: ``start``/``end`` in ms, ``text`` with ``\\n`` between lines.

    ``ident`` is the WebVTT cue identifier (or ``None``); ``settings`` the WebVTT cue settings
    string (``""`` when there are none).
    """

    start: int
    end: int
    text: str = ""
    ident: "str | None" = None
    settings: str = ""

    def __post_init__(self):
        for name in ("start", "end"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError("%s must be an int" % name)
        if self.start < 0:
            raise ValueError("start must not be negative")
        if self.end <= self.start:
            raise ValueError("end must be after start")

    @property
    def duration(self) -> int:
        return self.end - self.start

    @property
    def lines(self) -> list:
        return self.text.split("\n") if self.text else []


def prepare_text(text: str) -> str:
    """Normalise line endings of an input file to ``\\n``."""
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def sort_cues(cues) -> list:
    """Canonical order: by start, then end; stable for full ties."""
    return sorted(cues, key=lambda c: (c.start, c.end))


def strip_tags(text: str) -> str:
    """Remove formatting tags such as ``<i>``, ``</i>`` or ``<c.yellow>``."""
    return _TAG.sub("", text)


def visible_length(line: str) -> int:
    """Number of characters of ``line`` a viewer sees (tags removed)."""
    return len(strip_tags(line))


def chars_per_second(cue: Cue) -> Fraction:
    """Visible characters (line breaks not counted) per second of display time."""
    chars = sum(visible_length(line) for line in cue.lines)
    return Fraction(chars * 1000, cue.duration)
