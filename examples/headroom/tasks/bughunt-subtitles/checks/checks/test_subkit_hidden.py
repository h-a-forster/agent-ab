import unittest
from fractions import Fraction

from subkit import (Cue, chars_per_second, convert_fps, detect_format, dump_srt, dump_vtt,
                    fix_overlaps, format_time, lint, load, merge_repeats, parse_srt, parse_time,
                    parse_timing, parse_vtt, scale, shift, sort_cues, split_long, srt_to_vtt,
                    strip_tags, visible_length, vtt_to_srt, wrap_cues, wrap_text)


def spans(cues):
    return [(c.start, c.end, c.text) for c in cues]


class FractionSymptoms(unittest.TestCase):
    def test_parse_time_short_fractions(self):
        self.assertEqual(parse_time("00:00:01,5"), 1500)
        self.assertEqual(parse_time("00:00:01,05"), 1050)
        self.assertEqual(parse_time("00:00:01,005"), 1005)
        self.assertEqual(parse_time("00:01.25"), 1250)
        self.assertEqual(parse_time("1:00:00.1"), 3600100)
        self.assertEqual(parse_time(" 00:00:02,250 "), 2250)

    def test_fraction_limits(self):
        for bad in ("00:00:01,5000", "00:00:01,", "00:60:00,000", "00:00:60", "0:00:01.0000"):
            with self.assertRaises(ValueError, msg=bad):
                parse_time(bad)

    def test_parsers(self):
        cues = parse_srt("1\n00:00:01,5 --> 00:00:02,25\nx\n")
        self.assertEqual(spans(cues), [(1500, 2250, "x")])
        cues = parse_vtt("WEBVTT\n\n00:01.5 --> 00:02.75\ny\n")
        self.assertEqual(spans(cues), [(1500, 2750, "y")])
        self.assertEqual(parse_timing("00:00:01,5 --> 00:00:03.1   line:0   align:end"),
                         (1500, 3100, "line:0 align:end"))

    def test_load_and_convert(self):
        fmt, cues = load("1\n00:00:01,5 --> 00:00:02,0\nx\n")
        self.assertEqual((fmt, spans(cues)), ("srt", [(1500, 2000, "x")]))
        self.assertEqual(srt_to_vtt("1\n00:00:01,5 --> 00:00:02,0\nx\n"),
                         "WEBVTT\n\n00:00:01.500 --> 00:00:02.000\nx\n")


class RoundingSymptoms(unittest.TestCase):
    def test_scale_halves_up(self):
        self.assertEqual(spans(scale([Cue(1003, 2001, "a")], "1.5")), [(1505, 3002, "a")])
        self.assertEqual(spans(scale([Cue(1001, 2001, "a")], Fraction(3, 2))), [(1502, 3002, "a")])

    def test_scale_anchor_halves_up(self):
        self.assertEqual(spans(scale([Cue(1003, 3000, "a")], "1.5", anchor=2000)), [(505, 3500, "a")])
        self.assertEqual(spans(scale([Cue(1001, 3001, "a")], "1.5", anchor=2000)), [(502, 3502, "a")])

    def test_half_ms_end_is_kept(self):
        self.assertEqual(spans(scale([Cue(0, 2, "a")], "0.25")), [(0, 1, "a")])
        self.assertEqual(spans(scale([Cue(0, 1, "a")], "0.25")), [])

    def test_halves_below_anchor(self):
        self.assertEqual(spans(scale([Cue(9, 11, "a")], "0.5", anchor=10)), [(10, 11, "a")])
        self.assertEqual(spans(scale([Cue(3, 100, "a")], "1.5", anchor=8)), [(1, 146, "a")])

    def test_convert_fps(self):
        self.assertEqual(spans(convert_fps([Cue(12, 36, "a")], 25, 24)), [(13, 38, "a")])
        self.assertEqual(spans(convert_fps([Cue(1000, 2000, "a")], "24000/1001", 25)), [(959, 1918, "a")])
        self.assertEqual(spans(convert_fps([Cue(1000, 2000, "a")], 25, "23.976")), [(1043, 2085, "a")])

    def test_scale_validation(self):
        with self.assertRaises(TypeError):
            scale([Cue(0, 10)], 1.5)
        with self.assertRaises(ValueError):
            scale([Cue(0, 10)], 0)
        with self.assertRaises(ValueError):
            scale([Cue(0, 10)], "-2")


class TagSymptoms(unittest.TestCase):
    def test_strip_tags(self):
        self.assertEqual(strip_tags("<i>Hello</i> <b>x</b>"), "Hello x")
        self.assertEqual(strip_tags("<c.yellow>a</c> <v Roger>b</v> <00:00:01.000>c"), "a b c")
        self.assertEqual(strip_tags("</font>z<>"), "z")
        self.assertEqual(strip_tags("a < b > c"), "a  c")
        self.assertEqual(strip_tags("1 < 2"), "1 < 2")

    def test_visible_length(self):
        self.assertEqual(visible_length("<i>abc</i>"), 3)
        self.assertEqual(visible_length("</b></u>"), 0)

    def test_wrap_text(self):
        self.assertEqual(wrap_text("<i>The quick brown fox jumps over the lazy dog</i>", 30),
                         "<i>The quick brown fox\njumps over the lazy dog</i>")
        self.assertEqual(wrap_text("<i>abcdefghij</i>", 10), "<i>abcdefghij</i>")

    def test_wrap_cues(self):
        cues = [Cue(0, 1000, "<b>one two</b>\nthree <i>four</i>")]
        self.assertEqual(wrap_cues(cues, 18)[0].text, "<b>one two</b> three <i>four</i>")

    def test_cps_and_lint(self):
        self.assertEqual(chars_per_second(Cue(0, 1000, "<i>abc</i>\n<b>de</b>")), Fraction(5))
        cue = Cue(0, 3000, "<i>" + "x" * 42 + "</i>")
        self.assertEqual(lint([cue]), [])
        self.assertEqual(lint([Cue(0, 1000, "<i>" + "x" * 17 + "</i>")]), [])
        self.assertEqual(lint([Cue(0, 1000, "<i>" + "x" * 18 + "</i>")]), [(0, "too_fast")])


SRT_BOM = "﻿1\n00:00:01,000 --> 00:00:02,000\nHi\n\n2\n00:00:03,000 --> 00:00:04,000\nYo\n"
VTT_BOM = "﻿WEBVTT\n\n00:01.000 --> 00:02.000\nHi\n"


class BomSymptoms(unittest.TestCase):
    def test_parse_srt(self):
        self.assertEqual(spans(parse_srt(SRT_BOM)), [(1000, 2000, "Hi"), (3000, 4000, "Yo")])
        self.assertEqual(spans(parse_srt(SRT_BOM.replace("\n", "\r\n"))), [(1000, 2000, "Hi"), (3000, 4000, "Yo")])

    def test_detect_and_load(self):
        self.assertEqual(detect_format(SRT_BOM), "srt")
        self.assertEqual(detect_format(VTT_BOM), "vtt")
        self.assertEqual(detect_format("﻿00:00:01,000 --> 00:00:02,000\nx\n"), "srt")
        fmt, cues = load(SRT_BOM)
        self.assertEqual((fmt, len(cues)), ("srt", 2))
        fmt, cues = load(VTT_BOM.replace("\n", "\r\n"))
        self.assertEqual((fmt, spans(cues)), ("vtt", [(1000, 2000, "Hi")]))

    def test_conversions(self):
        self.assertEqual(srt_to_vtt(SRT_BOM),
                         "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHi\n\n00:00:03.000 --> 00:00:04.000\nYo\n")
        self.assertEqual(vtt_to_srt(VTT_BOM), "1\n00:00:01,000 --> 00:00:02,000\nHi\n")

    def test_detect_errors(self):
        with self.assertRaises(ValueError):
            detect_format("\n\nhello\n")
        with self.assertRaises(ValueError):
            detect_format("")


class OrderSymptoms(unittest.TestCase):
    def test_sort_cues(self):
        cues = [Cue(1000, 3000, "A"), Cue(1000, 2000, "B"), Cue(500, 4000, "C"),
                Cue(1000, 2000, "D")]
        self.assertEqual([c.text for c in sort_cues(cues)], ["C", "B", "D", "A"])

    def test_dump_srt_order(self):
        cues = [Cue(1000, 3000, "A"), Cue(1000, 2000, "B")]
        self.assertEqual(dump_srt(cues),
                         "1\n00:00:01,000 --> 00:00:02,000\nB\n\n2\n00:00:01,000 --> 00:00:03,000\nA\n")

    def test_dump_vtt_order(self):
        cues = [Cue(1000, 3000, "A", "a"), Cue(1000, 2000, "B", "b")]
        self.assertEqual(dump_vtt(cues),
                         "WEBVTT\n\nb\n00:00:01.000 --> 00:00:02.000\nB\n\na\n00:00:01.000 --> 00:00:03.000\nA\n")

    def test_fix_overlaps_combines_in_canonical_order(self):
        cues = [Cue(1000, 3000, "A"), Cue(1000, 2000, "B")]
        self.assertEqual(spans(fix_overlaps(cues)), [(1000, 3000, "B\nA")])

    def test_merge_repeats_order(self):
        cues = [Cue(0, 900, "x"), Cue(1000, 3000, "y"), Cue(1000, 1500, "x")]
        self.assertEqual(spans(merge_repeats(cues, 100)), [(0, 1500, "x"), (1000, 3000, "y")])

    def test_shift_and_lint_order(self):
        cues = [Cue(2000, 5000, "long"), Cue(2000, 2500, "short")]
        self.assertEqual([c.text for c in shift(cues, 100)], ["short", "long"])
        self.assertEqual(lint(cues), [(0, "too_short"), (1, "overlap")])

    def test_split_long_order(self):
        cues = [Cue(0, 3000, "L"), Cue(0, 1000, "S")]
        self.assertEqual(spans(split_long(cues, 2000)), [(0, 1000, "S"), (0, 1500, "L"), (1500, 3000, "L")])


class Regression(unittest.TestCase):
    def test_format_time(self):
        self.assertEqual(format_time(360000000), "100:00:00,000")
        self.assertEqual(format_time(0, "."), "00:00:00.000")
        with self.assertRaises(ValueError):
            format_time(-1)

    def test_parse_srt_details(self):
        text = ("\n\n00:00:01,000 --> 00:00:02,000 X1:10 X2:20\nno index   \n\n\n\n"
                "7\n00:00:03,000 --> 00:00:04,000\n\n")
        self.assertEqual(spans(parse_srt(text)), [(1000, 2000, "no index"), (3000, 4000, "")])
        with self.assertRaises(ValueError):
            parse_srt("1\nhello\n")

    def test_dump_srt_details(self):
        self.assertEqual(dump_srt([]), "")
        self.assertEqual(dump_srt([Cue(0, 1, "a\n\nb"), Cue(5, 6)]),
                         "1\n00:00:00,000 --> 00:00:00,001\na\nb\n\n2\n00:00:00,005 --> 00:00:00,006\n")

    def test_parse_vtt_details(self):
        text = ("WEBVTT\tKind: captions\nLanguage: en\n\nSTYLE\n::cue { color: red }\n\n"
                "REGION\nid:r1\n\nNOTE\nnothing\n\n  cue-1  \n00:00:01.000 --> 00:00:02.000  line:0\nA  \n\n"
                "NOTE: not a note\n00:00:03.000 --> 00:00:04.000\nB\n")
        cues = parse_vtt(text)
        self.assertEqual([(c.ident, c.settings, c.text) for c in cues],
                         [("cue-1", "line:0", "A"), ("NOTE: not a note", "", "B")])
        for bad in ("WEBVTTX\n\n00:01.000 --> 00:02.000\nA\n", "1\n00:00:01,000 --> 00:00:02,000\nA\n"):
            with self.assertRaises(ValueError):
                parse_vtt(bad)

    def test_vtt_to_srt_drops_ident(self):
        text = "WEBVTT\n\nid\n00:01.000 --> 00:02.000 align:start\nA\n"
        self.assertEqual(vtt_to_srt(text), "1\n00:00:01,000 --> 00:00:02,000\nA\n")
        self.assertEqual(dump_vtt([]), "WEBVTT\n")

    def test_shift_drops_and_clamps(self):
        cues = [Cue(0, 1000, "gone"), Cue(500, 1500, "clamped"), Cue(999, 1001, "tiny")]
        self.assertEqual(spans(shift(cues, -1000)), [(0, 1, "tiny"), (0, 500, "clamped")])

    def test_fix_overlaps_rules(self):
        cues = [Cue(0, 1000, "a"), Cue(950, 2000, "b"), Cue(2000, 3000, "c")]
        self.assertEqual(spans(fix_overlaps(cues, 100)), [(0, 850, "a"), (950, 1900, "b"), (2000, 3000, "c")])
        cues = [Cue(0, 1000, "a"), Cue(50, 500, "b"), Cue(900, 1200, "c")]
        self.assertEqual(spans(fix_overlaps(cues, 100)), [(0, 800, "a\nb"), (900, 1200, "c")])
        cues = [Cue(0, 1000, "a", "id1", "line:0"), Cue(0, 1000, "b", "id2")]
        (one,) = fix_overlaps(cues)
        self.assertEqual((one.text, one.ident, one.settings), ("a\nb", "id1", "line:0"))

    def test_inputs_not_modified(self):
        cues = [Cue(2000, 3000, "b"), Cue(0, 5000, "a")]
        before = list(cues)
        fix_overlaps(cues)
        merge_repeats(cues)
        shift(cues, 10)
        self.assertEqual(cues, before)

    def test_merge_repeats_bounds(self):
        cues = [Cue(0, 1000, "x"), Cue(1100, 2000, "x")]
        self.assertEqual(len(merge_repeats(cues, 100)), 1)
        self.assertEqual(len(merge_repeats(cues, 99)), 2)
        self.assertEqual(spans(merge_repeats([Cue(0, 3000, "x"), Cue(1000, 2000, "x")])), [(0, 3000, "x")])

    def test_split_long(self):
        self.assertEqual(spans(split_long([Cue(100, 111, "z")], 3)),
                         [(100, 103, "z"), (103, 106, "z"), (106, 109, "z"), (109, 111, "z")])
        parts = split_long([Cue(0, 4000, "w", "id", "align:start")], 2000)
        self.assertEqual([(p.start, p.end, p.ident, p.settings) for p in parts],
                         [(0, 2000, None, "align:start"), (2000, 4000, None, "align:start")])

    def test_wrap_rules(self):
        self.assertEqual(wrap_text("aa bb cc dd", 5), "aa bb\ncc dd")
        self.assertEqual(wrap_text("aaa bb cc", 6), "aaa\nbb cc")
        self.assertEqual(wrap_text("ab cd ef", 5), "ab\ncd ef")
        self.assertEqual(wrap_text("one two three four five six", 9), "one two\nthree\nfour five\nsix")
        self.assertEqual(wrap_text("tiny supercalifragilistic word", 8), "tiny\nsupercalifragilistic\nword")
        self.assertEqual(wrap_text(" \n "), "")

    def test_lint_rules(self):
        cues = [Cue(0, 999, "ok"), Cue(1000, 3000, "x" * 43), Cue(2500, 4000, "fine")]
        self.assertEqual(lint(cues), [(0, "too_short"), (1, "too_fast"), (1, "line_too_long"), (2, "overlap")])
        self.assertEqual(lint(cues, max_cps=100, width=50, min_duration=500), [(2, "overlap")])


if __name__ == "__main__":
    unittest.main()
