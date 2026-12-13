import unittest
from fractions import Fraction

from subkit import (Cue, chars_per_second, detect_format, dump_srt, dump_vtt, fix_overlaps,
                    format_time, lint, merge_repeats, parse_srt, parse_time, parse_vtt, scale,
                    shift, sort_cues, split_long, srt_to_vtt, wrap_text)

SRT = """1
00:00:01,000 --> 00:00:02,500
Hello there.

2
00:00:03,000 --> 00:00:04,000
General
Kenobi!
"""


class TimecodeTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_time("01:02:03,456"), 3723456)
        self.assertEqual(parse_time("02:03.456"), 123456)
        self.assertEqual(parse_time("00:00:07"), 7000)

    def test_format(self):
        self.assertEqual(format_time(3723456), "01:02:03,456")
        self.assertEqual(format_time(5, "."), "00:00:00.005")


class FormatTests(unittest.TestCase):
    def test_srt_round_trip(self):
        cues = parse_srt(SRT)
        self.assertEqual([(c.start, c.end, c.text) for c in cues],
                         [(1000, 2500, "Hello there."), (3000, 4000, "General\nKenobi!")])
        self.assertEqual(dump_srt(cues), SRT)

    def test_crlf(self):
        self.assertEqual(parse_srt(SRT.replace("\n", "\r\n")), parse_srt(SRT))

    def test_vtt(self):
        text = "WEBVTT - demo\n\nNOTE skip me\n\nintro\n00:01.000 --> 00:02.000 align:start\nHi\n"
        (cue,) = parse_vtt(text)
        self.assertEqual((cue.ident, cue.settings, cue.text), ("intro", "align:start", "Hi"))
        self.assertEqual(dump_vtt([cue]), "WEBVTT\n\nintro\n00:00:01.000 --> 00:00:02.000 align:start\nHi\n")

    def test_convert(self):
        self.assertEqual(detect_format(SRT), "srt")
        self.assertTrue(srt_to_vtt(SRT).startswith("WEBVTT\n\n00:00:01.000 --> 00:00:02.500\n"))


class EditTests(unittest.TestCase):
    def test_shift(self):
        cues = [Cue(500, 1500, "a"), Cue(2000, 3000, "b")]
        self.assertEqual(shift(cues, -1000), [Cue(0, 500, "a"), Cue(1000, 2000, "b")])

    def test_scale(self):
        self.assertEqual(scale([Cue(1000, 2000, "a")], 2), [Cue(2000, 4000, "a")])
        self.assertEqual(scale([Cue(1000, 2000, "a")], "0.5", anchor=2000), [Cue(1500, 2000, "a")])

    def test_sort(self):
        cues = [Cue(2000, 3000, "b"), Cue(1000, 2000, "a")]
        self.assertEqual([c.text for c in sort_cues(cues)], ["a", "b"])

    def test_fix_overlaps(self):
        cues = [Cue(1000, 3000, "a"), Cue(2500, 4000, "b")]
        self.assertEqual(fix_overlaps(cues, 100), [Cue(1000, 2400, "a"), Cue(2500, 4000, "b")])

    def test_merge(self):
        cues = [Cue(0, 1000, "x"), Cue(1050, 2000, "x"), Cue(2000, 2500, "y")]
        self.assertEqual(merge_repeats(cues, 50), [Cue(0, 2000, "x"), Cue(2000, 2500, "y")])

    def test_split(self):
        self.assertEqual(split_long([Cue(0, 10, "z")], 4),
                         [Cue(0, 4, "z"), Cue(4, 7, "z"), Cue(7, 10, "z")])

    def test_wrap(self):
        self.assertEqual(wrap_text("one two three four", 10), "one two\nthree four")
        self.assertEqual(wrap_text("  short   text "), "short text")

    def test_cps_and_lint(self):
        cue = Cue(0, 2000, "Hello\nworld")
        self.assertEqual(chars_per_second(cue), Fraction(5))
        self.assertEqual(lint([cue, Cue(1500, 2000, "x" * 50)]),
                         [(1, "overlap"), (1, "too_short"), (1, "too_fast"), (1, "line_too_long")])


if __name__ == "__main__":
    unittest.main()
