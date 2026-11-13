"""WebVTT (.vtt) reading and writing."""

from .cue import Cue, prepare_text, sort_cues
from .srt import _blocks, _text_lines
from .timecode import format_time, parse_timing

_SKIPPED_BLOCKS = ("NOTE", "STYLE", "REGION")


def is_vtt_signature(line: str) -> bool:
    """True for a first line ``WEBVTT``, optionally followed by a space or tab and more text."""
    return line == "WEBVTT" or line.startswith("WEBVTT ") or line.startswith("WEBVTT\t")


def _skipped(head: str) -> bool:
    if "-->" in head:
        return False
    for word in _SKIPPED_BLOCKS:
        if head == word or head.startswith(word + " ") or head.startswith(word + "\t"):
            return True
    return False


def parse_vtt(text: str) -> list:
    """Parse WebVTT text into cues, in file order."""
    text = prepare_text(text)
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.split("\n")
    if not is_vtt_signature(lines[0]):
        raise ValueError("missing WEBVTT signature")
    rest = lines[1:]
    while rest and rest[0].strip():
        rest = rest[1:]
    cues = []
    for block in _blocks(rest):
        head = block[0]
        if _skipped(head):
            continue
        if "-->" in head:
            ident, timing, body = None, head, block[1:]
        else:
            if len(block) < 2 or "-->" not in block[1]:
                raise ValueError("expected a timing line after %r" % head)
            ident, timing, body = head.strip(), block[1], block[2:]
        start, end, settings = parse_timing(timing)
        cues.append(Cue(start, end, "\n".join(line.rstrip() for line in body), ident, settings))
    return cues


def dump_vtt(cues) -> str:
    """Write cues as WebVTT in canonical order."""
    out = ["WEBVTT\n"]
    for cue in sort_cues(cues):
        block = []
        if cue.ident:
            block.append(cue.ident)
        timing = "%s --> %s" % (format_time(cue.start, "."), format_time(cue.end, "."))
        if cue.settings:
            timing += " " + cue.settings
        block.append(timing)
        block.extend(_text_lines(cue))
        out.append("\n".join(block) + "\n")
    return "\n".join(out)
