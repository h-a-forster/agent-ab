"""Format detection and conversion between SRT and WebVTT."""

from dataclasses import replace

from .cue import prepare_text
from .srt import dump_srt, parse_srt
from .vtt import dump_vtt, is_vtt_signature, parse_vtt


def detect_format(text: str) -> str:
    """``"vtt"`` or ``"srt"``, judged by the first non-blank line."""
    for line in prepare_text(text).split("\n"):
        if not line.strip():
            continue
        if is_vtt_signature(line):
            return "vtt"
        if line.strip().isdigit() or "-->" in line:
            return "srt"
        break
    raise ValueError("unknown subtitle format")


def load(text: str):
    """Detect the format and parse: returns ``(format, cues)``."""
    fmt = detect_format(text)
    return fmt, (parse_vtt(text) if fmt == "vtt" else parse_srt(text))


def srt_to_vtt(text: str) -> str:
    return dump_vtt(parse_srt(text))


def vtt_to_srt(text: str) -> str:
    return dump_srt([replace(c, ident=None, settings="") for c in parse_vtt(text)])
