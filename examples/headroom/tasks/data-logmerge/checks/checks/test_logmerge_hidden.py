import unittest
from datetime import datetime, timedelta, timezone

from logmerge import Record, Source, merge, render

UTC = timezone.utc


def dt(*a):
    return datetime(*a, tzinfo=UTC)


def one(text, **kw):
    records, errors = merge([Source("s", text, **kw)])
    if errors or len(records) != 1:
        raise AssertionError(f"expected one record, got {records!r} {errors!r}")
    return records[0]


def errs(text, **kw):
    return merge([Source("s", text, **kw)])[1]


class FormatA(unittest.TestCase):
    def test_basic_and_fraction(self):
        r = one("2024-03-05 14:02:07,5 info [db] connected")
        self.assertEqual(r, Record(dt(2024, 3, 5, 14, 2, 7, 500000), "INFO", "s", "db", "connected", 1))
        self.assertEqual(one("2024-03-05T14:02:07.000250 INFO [db] x").ts, dt(2024, 3, 5, 14, 2, 7, 250))
        self.assertEqual(one("2024-03-05 14:02:07 INFO [db] x").ts, dt(2024, 3, 5, 14, 2, 7))

    def test_aliases_and_spacing(self):
        r = one("2024-03-05 14:02:07   Warning    [cache layer] evicted 3   \t")
        self.assertEqual((r.level, r.component, r.message), ("WARN", "cache layer", "evicted 3"))
        self.assertEqual(one("2024-03-05 14:02:07 err [x] m").level, "ERROR")
        self.assertEqual(one("2024-03-05 14:02:07 CRITICAL [x] m").level, "FATAL")
        self.assertEqual(one("2024-03-05 14:02:07 trace [x] m").level, "TRACE")

    def test_empty_message_and_leading_space_kept(self):
        self.assertEqual(one("2024-03-05 14:02:07 INFO [x]").message, "")
        self.assertEqual(one("2024-03-05 14:02:07 INFO [x]   ").message, "")
        self.assertEqual(one("2024-03-05 14:02:07 INFO [x]  two").message, " two")

    def test_offset(self):
        r = one("2024-03-01 01:30:00 INFO [x] m", utc_offset=timedelta(hours=2))
        self.assertEqual(r.ts, dt(2024, 2, 29, 23, 30))
        r = one("2024-12-31 23:30:00 INFO [x] m", utc_offset=timedelta(hours=-5, minutes=-30))
        self.assertEqual(r.ts, dt(2025, 1, 1, 5, 0))
        self.assertEqual(r.ts.utcoffset(), timedelta(0))

    def test_errors(self):
        bad = [
            "2024-02-30 10:00:00 INFO [x] m",
            "2024-13-01 10:00:00 INFO [x] m",
            "2024-03-01 24:00:00 INFO [x] m",
            "2024-3-01 10:00:00 INFO [x] m",
            "2024-03-01  10:00:00 INFO [x] m",
            "2024-03-01 10:00:00,1234567 INFO [x] m",
            "2024-03-01 10:00:00, INFO [x] m",
            "2024-03-01 10:00:00 NOTICE [x] m",
            "2024-03-01 10:00:00 INFO [] m",
            "2024-03-01 10:00:00 INFO [x]m",
            "2024-03-01 10:00:00 INFO x m",
            "2024-03-01 10:00:00INFO [x] m",
            "2023-02-29 10:00:00 INFO [x] m",
        ]
        for line in bad:
            self.assertEqual(errs(line), [("s", 1)], line)


class FormatB(unittest.TestCase):
    def test_basic(self):
        r = one("<34>Mar  5 14:02:07 web01 sshd[1234]: Failed password", year=2023)
        self.assertEqual(r, Record(dt(2023, 3, 5, 14, 2, 7), "FATAL", "s", "sshd", "Failed password", 1))

    def test_pri_levels(self):
        expect = {0: "FATAL", 1: "FATAL", 2: "FATAL", 3: "ERROR", 4: "WARN", 5: "INFO", 6: "INFO",
                  7: "DEBUG", 15: "DEBUG", 191: "DEBUG", 188: "WARN", 13: "INFO"}
        for pri, level in expect.items():
            self.assertEqual(one(f"<{pri}>Jan 05 00:00:00 h t: m").level, level, pri)

    def test_day_forms_tag_without_pid_and_empty_message(self):
        self.assertEqual(one("<6>Jan 15 01:02:03 h kernel: up   ").ts, dt(2024, 1, 15, 1, 2, 3))
        r = one("<6>Jan 15 01:02:03 h kernel:")
        self.assertEqual((r.component, r.message), ("kernel", ""))
        self.assertEqual(one("<6>Jan 15 01:02:03 h k:  x").message, " x")

    def test_offset_applies(self):
        r = one("<6>Jan  1 00:10:00 h t: m", utc_offset=timedelta(hours=1), year=2025)
        self.assertEqual(r.ts, dt(2024, 12, 31, 23, 10))

    def test_year_rollover(self):
        text = "\n".join([
            "<6>Nov 30 10:00:00 h t: a",
            "<6>Dec 31 23:59:59 h t: b",
            "2025-06-01 00:00:00 INFO [x] app line does not matter",
            "<6>Jan  1 00:00:01 h t: c",
            "<6>Jan  1 00:00:02 h t: d",
            "<6>Mar  1 00:00:00 h t: e",
            "<6>Feb  2 00:00:00 h t: f",
        ])
        records, errors = merge([Source("s", text, year=2024)])
        self.assertEqual(errors, [])
        by_msg = {r.message: r.ts for r in records}
        self.assertEqual(by_msg["a"], dt(2024, 11, 30, 10))
        self.assertEqual(by_msg["b"], dt(2024, 12, 31, 23, 59, 59))
        self.assertEqual(by_msg["c"], dt(2025, 1, 1, 0, 0, 1))
        self.assertEqual(by_msg["d"], dt(2025, 1, 1, 0, 0, 2))
        self.assertEqual(by_msg["e"], dt(2025, 3, 1))
        self.assertEqual(by_msg["f"], dt(2026, 2, 2))

    def test_error_lines_do_not_move_year(self):
        text = "\n".join([
            "<6>Mar  1 00:00:00 h t: a",
            "<6>Feb 31 00:00:00 h t: bad date",
            "<6>Mar  2 00:00:00 h t: b",
        ])
        records, errors = merge([Source("s", text, year=2024)])
        self.assertEqual(errors, [("s", 2)])
        self.assertEqual([r.ts for r in records], [dt(2024, 3, 1), dt(2024, 3, 2)])

    def test_leap_day_after_rollover(self):
        text = "<6>Dec 31 00:00:00 h t: a\n<6>Feb 29 00:00:00 h t: b\n<6>Feb 29 00:00:00 h t: c"
        records, errors = merge([Source("s", text, year=2023)])
        self.assertEqual([r.ts for r in records], [dt(2023, 12, 31), dt(2024, 2, 29), dt(2024, 2, 29)])
        records, errors = merge([Source("s", text, year=2024)])
        self.assertEqual(errors, [("s", 2), ("s", 3)])

    def test_errors(self):
        bad = [
            "<192>Jan  5 00:00:00 h t: m",
            "<1000>Jan  5 00:00:00 h t: m",
            "<>Jan  5 00:00:00 h t: m",
            "<6>JAN  5 00:00:00 h t: m",
            "<6>Jan 5 00:00:00 h t: m",
            "<6>Jan  5 00:00:00 h t m",
            "<6>Jan  5 00:00:00 h t:m",
            "<6>Jan  0 00:00:00 h t: m",
            "<6>Jan  5 00:00:00 h t[12a]: m",
            "<6>Jan  5 00:00:00 h t[]: m",
            "<6>Jan  5 25:00:00 h t: m",
            "<6>Jan  5 00:00:00 h",
        ]
        for line in bad:
            self.assertEqual(errs(line), [("s", 1)], line)


class FormatC(unittest.TestCase):
    def test_basic(self):
        r = one('{"t": 1709647327123, "lvl": "warning", "src": "auth", "msg": "slow  ", "x": [1]}',
                utc_offset=timedelta(hours=3))
        self.assertEqual(r, Record(dt(2024, 3, 5, 14, 2, 7, 123000), "WARN", "s", "auth", "slow  ", 1))

    def test_default_component_and_negative_time(self):
        r = one('{"t": -1500, "lvl": "INFO", "msg": "a\\nb"}')
        self.assertEqual((r.ts, r.component, r.message), (dt(1969, 12, 31, 23, 59, 58, 500000), "-", "a\nb"))

    def test_errors(self):
        bad = [
            '{"t": true, "lvl": "INFO", "msg": "m"}',
            '{"t": 1.5, "lvl": "INFO", "msg": "m"}',
            '{"t": "1", "lvl": "INFO", "msg": "m"}',
            '{"lvl": "INFO", "msg": "m"}',
            '{"t": 1, "msg": "m"}',
            '{"t": 1, "lvl": "INFO"}',
            '{"t": 1, "lvl": "LOUD", "msg": "m"}',
            '{"t": 1, "lvl": "INFO", "msg": 5}',
            '{"t": 1, "lvl": "INFO", "msg": "m", "src": null}',
            '{"t": 1, "lvl": "INFO", "msg": "m"',
            '[1, 2]',
            'hello',
        ]
        for line in bad:
            self.assertEqual(errs(line), [("s", 1)], line)


class Continuations(unittest.TestCase):
    def test_appended_with_leading_whitespace(self):
        text = ("2024-03-05 14:02:07 ERROR [api] boom\r\n"
                "  Traceback (most recent call last):  \r\n"
                "\r\n"
                "   \t \r\n"
                "\tFile x, line 3\r\n"
                "2024-03-05 14:02:08 INFO [api] next\r\n")
        records, errors = merge([Source("s", text)])
        self.assertEqual(errors, [])
        self.assertEqual(records[0].message, "boom\n  Traceback (most recent call last):\n\tFile x, line 3")
        self.assertEqual((records[0].line, records[1].line), (1, 6))

    def test_after_error_or_at_start(self):
        text = "\n".join([
            "  orphan",
            "2024-03-05 14:02:07 INFO [api] ok",
            "    attached",
            "garbage line",
            "    lost",
            "",
            "    lost too",
            "<6>Mar  5 14:02:09 h t: b",
            "  to b",
        ])
        records, errors = merge([Source("s", text)])
        self.assertEqual(errors, [("s", 1), ("s", 4), ("s", 5), ("s", 7)])
        self.assertEqual([r.message for r in records], ["ok\n    attached", "b\n  to b"])

    def test_continuation_follows_its_own_source(self):
        a = Source("a", "2024-03-05 10:00:00 INFO [x] first\n")
        b = Source("b", "   cont\n")
        records, errors = merge([a, b])
        self.assertEqual(errors, [("b", 1)])
        self.assertEqual(records[0].message, "first")

    def test_lone_cr_line_endings(self):
        text = "2024-03-05 10:00:00 INFO [x] a\r  more\r2024-03-05 10:00:01 INFO [x] b"
        records, errors = merge([Source("s", text)])
        self.assertEqual([(r.message, r.line) for r in records], [("a\n  more", 1), ("b", 3)])


class Merging(unittest.TestCase):
    def test_sort_ties_by_source_then_line(self):
        s1 = Source("one", "2024-03-05 10:00:01 INFO [x] p\n2024-03-05 10:00:00 INFO [x] q\n")
        s2 = Source("two", '{"t": 1709632800000, "lvl": "INFO", "src": "y", "msg": "r"}\n'
                           "<6>Mar  5 10:00:01 h z: s\n", year=2024)
        s3 = Source("three", "2024-03-05 11:00:00 DEBUG [x] t\n", utc_offset=timedelta(hours=1))
        records, errors = merge([s1, s2, s3])
        self.assertEqual(errors, [])
        self.assertEqual([(r.source, r.message) for r in records],
                         [("one", "q"), ("two", "r"), ("three", "t"), ("one", "p"), ("two", "s")])

    def test_cross_source_duplicates(self):
        a = Source("a", "2024-03-05 10:00:00 INFO [x] same\n2024-03-05 10:00:00 INFO [x] same\n")
        b = Source("b", "2024-03-05 12:00:00 info [x] same\n2024-03-05 12:00:00 WARN [x] same\n",
                   utc_offset=timedelta(hours=2))
        c = Source("c", '{"t": 1709632800000, "lvl": "INFO", "src": "x", "msg": "same"}\n'
                        '{"t": 1709632800000, "lvl": "INFO", "src": "y", "msg": "same"}\n')
        records, _ = merge([a, b, c])
        self.assertEqual([(r.source, r.line, r.level, r.component) for r in records],
                         [("a", 1, "INFO", "x"), ("a", 2, "INFO", "x"), ("b", 2, "WARN", "x"),
                          ("c", 2, "INFO", "y")])

    def test_duplicates_compare_full_message(self):
        a = Source("a", "2024-03-05 10:00:00 INFO [x] same\n  tail\n")
        b = Source("b", "2024-03-05 10:00:00 INFO [x] same\n")
        records, _ = merge([a, b])
        self.assertEqual(len(records), 2)

    def test_dedup_before_min_level(self):
        a = Source("a", "2024-03-05 10:00:00 DEBUG [x] m\n2024-03-05 10:00:05 ERROR [x] e\n")
        b = Source("b", "2024-03-05 10:00:00 DEBUG [x] m\n2024-03-05 10:00:05 ERROR [x] e\n"
                        "bad\n")
        records, errors = merge([a, b], min_level="warning")
        self.assertEqual([(r.source, r.message) for r in records], [("a", "e")])
        self.assertEqual(errors, [("b", 3)])

    def test_min_level_values(self):
        src = Source("s", "\n".join(f"2024-03-05 10:00:0{i} {lvl} [x] m"
                                    for i, lvl in enumerate(["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"])))
        self.assertEqual(len(merge([src])[0]), 6)
        self.assertEqual([r.level for r in merge([src], min_level="Err")[0]], ["ERROR", "FATAL"])
        self.assertEqual([r.level for r in merge([src], min_level="critical")[0]], ["FATAL"])
        with self.assertRaises(ValueError):
            merge([src], min_level="NOTICE")
        with self.assertRaises(ValueError):
            merge([], min_level="verbose")
        self.assertEqual(merge([]), ([], []))

    def test_duplicate_names(self):
        with self.assertRaises(ValueError):
            merge([Source("a", ""), Source("a", "")])

    def test_errors_ordered_by_source_position(self):
        records, errors = merge([Source("z", "x\n\ny"), Source("a", "q")])
        self.assertEqual(errors, [("z", 1), ("z", 3), ("a", 1)])


class Render(unittest.TestCase):
    def test_render(self):
        recs = [Record(dt(2024, 3, 5, 14, 2, 7, 999999), "INFO", "api", "db", "a\n  b\n", 1),
                Record(dt(2024, 3, 5, 14, 2, 8), "ERROR", "w", "-", "", 2)]
        self.assertEqual(render(recs),
                         "2024-03-05T14:02:07.999Z INFO  api/db: a\n"
                         "    |   b\n"
                         "    | \n"
                         "2024-03-05T14:02:08.000Z ERROR w/-: \n")
        self.assertEqual(render([]), "")
        self.assertEqual(render([Record(dt(2024, 1, 1, 0, 0, 0, 7600), "DEBUG", "a", "b", "c", 1)]),
                         "2024-01-01T00:00:00.007Z DEBUG a/b: c\n")

    def test_end_to_end(self):
        src = Source("api", "2024-03-05 15:02:07,0425 warn [db] slow\n\tquery=1\n",
                     utc_offset=timedelta(hours=1))
        self.assertEqual(render(merge([src])[0]),
                         "2024-03-05T14:02:07.042Z WARN  api/db: slow\n    | \tquery=1\n")


if __name__ == "__main__":
    unittest.main()
