# subkit

Read, write, retime and tidy SRT and WebVTT subtitles. Standard library only.

```python
from subkit import fix_overlaps, load, shift, srt_to_vtt, wrap_cues, dump_srt

fmt, cues = load(open("movie.srt", encoding="utf-8").read())
cues = wrap_cues(fix_overlaps(shift(cues, -1500), min_gap=80))
print(dump_srt(cues))
```

This file is the specification of the library's behaviour.

## Timestamps (`subkit.timecode`)

* All times are `int` milliseconds.
* `parse_time(text) -> int` accepts, after stripping surrounding whitespace,
  `[H:]MM:SS[<sep>F]`: optional hours of one or more digits followed by `:`, then minutes and
  seconds of exactly two digits each (00-59), then optionally a separator (`,` or `.`, either is
  accepted in both formats) and a fraction of **1 to 3 digits**. The fraction is a decimal
  fraction of a second: `,5` is 500 ms, `,05` is 50 ms, `,005` is 5 ms. Anything else
  (including a fraction of 4 or more digits) is a `ValueError`.
* `format_time(ms, sep=",") -> str` gives `HH:MM:SS<sep>mmm` with at least two hour digits
  (`format_time(360000000) == "100:00:00,000"`). Negative times are a `ValueError`.
* `parse_timing(line) -> (start, end, rest)` splits a `start --> end [settings]` line; `rest`
  is the text after the end time with whitespace runs collapsed to single spaces.

## Cues (`subkit.cue`)

* `Cue(start, end, text="", ident=None, settings="")`, frozen. `start >= 0` and `end > start`
  (ints), else `ValueError`/`TypeError`. `text` holds the lines joined with `\n`; `cue.lines`
  is the list of lines (`[]` for empty text) and `cue.duration` is `end - start`.
* **Canonical order** (`sort_cues(cues) -> list`) sorts by `start`, then by `end`; cues equal
  in both keep their input order. `dump_srt`, `dump_vtt` and every function in `subkit.edit`
  that returns a list (except `wrap_cues`) return their cues in canonical order, and their
  logic walks the cues in that order.
* A **tag** is a `<`, then any characters other than `<` and `>`, then `>`: `<i>`, `</i>`,
  `<b>`, `</font>`, `<c.yellow>`, `<v Roger>`, `<00:00:01.000>`. `strip_tags(text)` removes all
  tags. `visible_length(line)` is the length of the line without its tags.
* `chars_per_second(cue) -> Fraction`: the visible characters of all lines (line breaks not
  counted) times 1000 divided by the duration in ms.

## Input text

All parsers and `detect_format` first normalise line endings (`\r\n` and `\r` become `\n`)
and ignore one byte order mark (`﻿`) at the very start of the text. A blank line is a
line that is empty or only whitespace.

## SRT (`subkit.srt`)

* `parse_srt(text) -> list[Cue]` in file order. Blocks are separated by one or more blank
  lines. A block is an optional index line (digits only; ignored) followed by a timing line and
  zero or more text lines. A block without a timing line in that place is a `ValueError`. Text
  lines lose trailing whitespace. SRT cues have `ident=None` and `settings=""`.
* `dump_srt(cues) -> str`: cues in canonical order, numbered from 1. Each block is
  `index\nHH:MM:SS,mmm --> HH:MM:SS,mmm\n` followed by each non-blank text line and `\n`;
  blocks are separated by one empty line. No cues gives `""`.

## WebVTT (`subkit.vtt`)

* `parse_vtt(text) -> list[Cue]` in file order. The first line must be `WEBVTT`, optionally
  followed by a space or tab and more text (else `ValueError`); the header runs to the first
  blank line and is ignored. Blocks whose first line is `NOTE`, `STYLE` or `REGION` (alone, or
  followed by a space or tab) and contains no `-->` are skipped. In a cue block the line before
  the timing line, if any, is the identifier (`ident`, stripped); the timing line's `rest` is
  `settings`.
* `dump_vtt(cues) -> str`: `WEBVTT\n`, then for each cue in canonical order an empty line, the
  identifier line if `ident` is non-empty, `HH:MM:SS.mmm --> HH:MM:SS.mmm` (plus a space and the
  settings when not empty), and each non-blank text line, every line ending in `\n`.

## Detection and conversion (`subkit.convert`)

* `detect_format(text)`: looks at the first non-blank line. `"vtt"` if it is a WEBVTT
  signature line (as above), `"srt"` if it is digits only (surrounding whitespace allowed) or
  contains `-->`, otherwise `ValueError`.
* `load(text) -> (format, cues)` detects and parses.
* `srt_to_vtt(text)` is `dump_vtt(parse_srt(text))`; `vtt_to_srt(text)` drops identifiers and
  settings and is otherwise `dump_srt(parse_vtt(text))`.

## Editing (`subkit.edit`)

Every function returns new cues and never modifies its input.

* **Retiming.** `shift(cues, delta_ms)` adds `delta_ms` to both times. `scale(cues, factor,
  anchor=0)` maps each time `t` to `anchor + (t - anchor) * factor`, computed exactly (factor is
  an `int`, `str` or `Fraction`; floats are a `TypeError`; factor must be positive) and rounded to
  the nearest millisecond, **exact halves rounding up** (towards positive infinity:
  `1504.5 -> 1505`, `-2.5 -> -2`). `convert_fps(cues, src_fps, dst_fps)` is
  `scale(cues, Fraction(src_fps) / Fraction(dst_fps))`. After retiming, a cue whose end is at or
  before 0 is dropped, a negative start becomes 0, and a cue whose end is then not after its
  start is dropped.
* **Overlap repair.** `fix_overlaps(cues, min_gap=0)` walks the cues in canonical order keeping
  an output list. When a cue starts less than `min_gap` ms after the end of the last output
  cue, that output cue's end becomes `cue.start - min_gap` if that is still after its start;
  otherwise the two are combined into one cue: the earlier cue's start, ident and settings, the
  later of the two ends, and text `earlier.text + "\n" + cue.text`. A combined cue is then
  compared with the next cue in the same way.
* **Merging.** `merge_repeats(cues, max_gap=0)` walks the cues in canonical order and extends
  the last output cue (end = the later of the two ends) instead of adding a cue whose text is
  identical to it and which starts at most `max_gap` ms after its end (overlapping cues count).
* **Splitting.** `split_long(cues, max_duration)`: a cue longer than `max_duration` becomes
  `ceil(duration / max_duration)` consecutive cues with the same text and settings and
  `ident=None`, whose durations differ by at most 1 ms, the longer ones first.
* **Wrapping.** `wrap_text(text, width=42) -> str`: the words of `text` (split on any
  whitespace) joined by single spaces if that fits in `width` visible characters. Otherwise the
  best two-line break: among the word boundaries where both lines fit, the one with the smallest
  difference between the two lines' visible lengths, ties going to the shorter top line. If no
  two-line break fits, greedy filling: each line takes words while its visible length stays
  within `width` (a single word longer than `width` gets a line of its own). Lengths are always
  visible lengths. `wrap_cues(cues, width=42)` applies it to each cue's text, keeping the order.
* **Linting.** `lint(cues, max_cps=17, width=42, min_duration=1000) -> list[(index, kind)]`
  where `index` is the position in canonical order; per cue, kinds in the order `overlap`
  (starts before the previous cue in canonical order ends), `too_short` (duration below
  `min_duration`), `too_fast` (`chars_per_second` above `max_cps`), `line_too_long` (a line
  whose visible length exceeds `width`).

Run the tests with `python -m unittest discover -s tests -t .`.
