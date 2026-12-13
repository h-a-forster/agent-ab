"""Retiming, overlap repair, merging, splitting, wrapping and linting of cue lists."""

import math
from dataclasses import replace
from fractions import Fraction

from .cue import Cue, chars_per_second, sort_cues, visible_length

LINT_KINDS = ("overlap", "too_short", "too_fast", "line_too_long")


def _fraction(value, what: str) -> Fraction:
    if isinstance(value, float) or isinstance(value, bool):
        raise TypeError("%s: use int, str or Fraction, not %s" % (what, type(value).__name__))
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise ValueError("%s: not a number: %r" % (what, value)) from None


def _round_ms(value: Fraction) -> int:
    return math.floor(value + Fraction(1, 2))


def _retimed(cues, start_of, end_of) -> list:
    out = []
    for cue in cues:
        start, end = start_of(cue), end_of(cue)
        if end <= 0:
            continue
        start = max(0, start)
        if end <= start:
            continue
        out.append(replace(cue, start=start, end=end))
    return sort_cues(out)


def shift(cues, delta_ms: int) -> list:
    """Move every cue by ``delta_ms`` (README: Retiming)."""
    if not isinstance(delta_ms, int) or isinstance(delta_ms, bool):
        raise TypeError("delta_ms must be an int")
    return _retimed(cues, lambda c: c.start + delta_ms, lambda c: c.end + delta_ms)


def scale(cues, factor, anchor: int = 0) -> list:
    """Stretch times around ``anchor``: ``t -> anchor + (t - anchor) * factor``."""
    f = _fraction(factor, "factor")
    if f <= 0:
        raise ValueError("factor must be positive")

    def at(t):
        return _round_ms(anchor + (t - anchor) * f)

    return _retimed(cues, lambda c: at(c.start), lambda c: at(c.end))


def convert_fps(cues, src_fps, dst_fps) -> list:
    """Retime cues made for ``src_fps`` video to play against ``dst_fps`` video."""
    src = _fraction(src_fps, "src_fps")
    dst = _fraction(dst_fps, "dst_fps")
    if src <= 0 or dst <= 0:
        raise ValueError("frame rates must be positive")
    return scale(cues, src / dst)


def fix_overlaps(cues, min_gap: int = 0) -> list:
    """Make every cue end at least ``min_gap`` ms before the next one starts."""
    if min_gap < 0:
        raise ValueError("min_gap must not be negative")
    out = []
    for cue in sort_cues(cues):
        if out:
            prev = out[-1]
            if cue.start < prev.end + min_gap:
                new_end = cue.start - min_gap
                if new_end > prev.start:
                    out[-1] = replace(prev, end=new_end)
                else:
                    out[-1] = replace(prev, end=max(prev.end, cue.end),
                                      text=prev.text + "\n" + cue.text)
                    continue
        out.append(cue)
    return out


def merge_repeats(cues, max_gap: int = 0) -> list:
    """Join consecutive cues with identical text that are at most ``max_gap`` ms apart."""
    out = []
    for cue in sort_cues(cues):
        if out and cue.text == out[-1].text and cue.start - out[-1].end <= max_gap:
            out[-1] = replace(out[-1], end=max(out[-1].end, cue.end))
        else:
            out.append(cue)
    return out


def split_long(cues, max_duration: int) -> list:
    """Cut cues longer than ``max_duration`` into equal parts (README: Splitting)."""
    if max_duration <= 0:
        raise ValueError("max_duration must be positive")
    out = []
    for cue in sort_cues(cues):
        parts = -(-cue.duration // max_duration)
        if parts <= 1:
            out.append(cue)
            continue
        base, extra = divmod(cue.duration, parts)
        t = cue.start
        for i in range(parts):
            length = base + (1 if i < extra else 0)
            out.append(Cue(t, t + length, cue.text, None, cue.settings))
            t += length
    return out


def _greedy(words, width):
    lines = []
    current = []
    for word in words:
        candidate = current + [word]
        if current and visible_length(" ".join(candidate)) > width:
            lines.append(" ".join(current))
            current = [word]
        else:
            current = candidate
    if current:
        lines.append(" ".join(current))
    return lines


def wrap_text(text: str, width: int = 42) -> str:
    """Re-break subtitle text into lines of at most ``width`` visible characters."""
    if width <= 0:
        raise ValueError("width must be positive")
    words = text.split()
    if not words:
        return ""
    joined = " ".join(words)
    if visible_length(joined) <= width:
        return joined
    best = None
    for i in range(1, len(words)):
        top, bottom = " ".join(words[:i]), " ".join(words[i:])
        lt, lb = visible_length(top), visible_length(bottom)
        if lt > width or lb > width:
            continue
        key = (abs(lt - lb), lt)
        if best is None or key < best[0]:
            best = (key, top + "\n" + bottom)
    if best is not None:
        return best[1]
    return "\n".join(_greedy(words, width))


def wrap_cues(cues, width: int = 42) -> list:
    """``wrap_text`` applied to every cue, order unchanged."""
    return [replace(c, text=wrap_text(c.text, width)) for c in cues]


def lint(cues, max_cps=17, width: int = 42, min_duration: int = 1000) -> list:
    """Problems as ``(index, kind)`` pairs; index into ``sort_cues(cues)``."""
    limit = _fraction(max_cps, "max_cps")
    problems = []
    ordered = sort_cues(cues)
    for i, cue in enumerate(ordered):
        found = set()
        if i and cue.start < ordered[i - 1].end:
            found.add("overlap")
        if cue.duration < min_duration:
            found.add("too_short")
        if chars_per_second(cue) > limit:
            found.add("too_fast")
        if any(visible_length(line) > width for line in cue.lines):
            found.add("line_too_long")
        problems.extend((i, kind) for kind in LINT_KINDS if kind in found)
    return problems
