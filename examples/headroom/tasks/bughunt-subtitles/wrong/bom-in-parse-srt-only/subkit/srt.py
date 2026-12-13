"""SubRip (.srt) reading and writing."""

from .cue import Cue, prepare_text, sort_cues
from .timecode import format_time, parse_timing


def _blocks(lines):
    block = []
    for line in lines:
        if line.strip():
            block.append(line)
        elif block:
            yield block
            block = []
    if block:
        yield block


def parse_srt(text: str) -> list:
    """Parse SRT text into cues, in file order."""
    if text.startswith("\ufeff"):
        text = text[1:]
    cues = []
    for block in _blocks(prepare_text(text).split("\n")):
        i = 0
        if block[0].strip().isdigit() and len(block) > 1 and "-->" in block[1]:
            i = 1
        if "-->" not in block[i]:
            raise ValueError("expected a timing line, got %r" % block[i])
        start, end, _ = parse_timing(block[i])
        body = "\n".join(line.rstrip() for line in block[i + 1:])
        cues.append(Cue(start, end, body))
    return cues


def _text_lines(cue):
    return [line for line in cue.lines if line.strip()]


def dump_srt(cues) -> str:
    """Write cues as SRT in canonical order, numbered from 1."""
    blocks = []
    for n, cue in enumerate(sort_cues(cues), 1):
        out = [str(n), "%s --> %s" % (format_time(cue.start, ","), format_time(cue.end, ","))]
        out.extend(_text_lines(cue))
        blocks.append("\n".join(out) + "\n")
    return "\n".join(blocks)
