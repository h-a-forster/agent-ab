import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sensorclean import Bucket, process

UTC = timezone.utc
D = Decimal
H = timedelta(hours=1)


def t(h, m=0, s=0, day=1):
    return datetime(2024, 5, day, h, m, s, tzinfo=UTC)


def iso(h, m=0, s=0):
    return f"2024-05-01T{h:02d}:{m:02d}:{s:02d}Z"


def line(sensor, at, value, unit):
    return f"sensor={sensor} at={at} value={value} unit={unit}"


def run(lines, start=t(10), end=t(11), **kw):
    return process("\n".join(lines) + "\n", start, end, **kw)


def values(rep, sensor):
    return [(b.value, b.flag) for b in rep.series[sensor]]


class Arguments(unittest.TestCase):
    def test_invalid(self):
        bad = [
            (datetime(2024, 5, 1, 10), t(11), {}),
            (t(10), datetime(2024, 5, 1, 11), {}),
            (t(10), t(10), {}),
            (t(11), t(10), {}),
            (t(10), t(11, 30), {}),
            (t(10), t(11), {"bucket": timedelta(0)}),
            (t(10), t(11), {"bucket": -H}),
            (t(10), t(11), {"bucket": timedelta(minutes=25)}),
            (t(10), t(11), {"max_gap": -1}),
        ]
        for start, end, kw in bad:
            with self.assertRaises(ValueError, msg=(start, end, kw)):
                process(None, start, end, **kw)

    def test_valid_odd_bucket(self):
        rep = run([line("T1", iso(10, 20), "1", "C")], end=t(10, 40), bucket=timedelta(minutes=20))
        self.assertEqual(values(rep, "T1"), [(None, "-"), (D("1.0"), "m")])


class Syntax(unittest.TestCase):
    def test_syntax_rejections(self):
        ok = line("T1", iso(10), "20", "C")
        bad = [
            "sensor=T1 at=2024-05-01T10:00:00Z value=20",
            "sensor=T1 sensor=T2 at=2024-05-01T10:00:00Z value=20 unit=C",
            ok + " unit=C",
            line("X1", iso(10), "20", "C"),
            line("T", iso(10), "20", "C"),
            line("T-1", iso(10), "20", "C"),
            line("t1", iso(10), "20", "C"),
            line("T1", "2024-05-01 10:00:00Z", "20", "C"),
            line("T1", "2024-05-01T10:00:00", "20", "C"),
            line("T1", "2024-02-30T10:00:00Z", "20", "C"),
            line("T1", "2024-05-01T10:00:00+0200", "20", "C"),
            line("T1", "2024-05-01T10:00Z", "20", "C"),
            line("T1", iso(10), "1e3", "C"),
            line("T1", iso(10), "1.", "C"),
            line("T1", iso(10), ".5", "C"),
            line("T1", iso(10), "20,5", "C"),
            line("T1", iso(10), "NaN", "C"),
            line("T1", iso(10), "", "C"),
            ok + " =x",
            ok + " flag",
        ]
        rep = run(bad + [ok])
        self.assertEqual(rep.rejected, [(i, "syntax") for i in range(1, len(bad) + 1)])
        self.assertEqual(values(rep, "T1"), [(D("20.0"), "m")])

    def test_ignored_lines_and_separators(self):
        text = ("# header\n"
                "\n"
                "   \t\n"
                "   # indented comment value=1\n"
                "\tunit=C  value=+20.50\tnote=a=b   at=2024-05-01T12:30:00+02:00 sensor=T1  \r\n")
        rep = process(text, t(10), t(11))
        self.assertEqual(rep.rejected, [])
        self.assertEqual(values(rep, "T1"), [(D("20.5"), "m")])

    def test_unit_rejections_case_sensitive(self):
        bad = [line("T1", iso(10), "20", "c"), line("T1", iso(10), "20", "%"),
               line("H1", iso(10), "20", "C"), line("P1", iso(10), "1000", "Pa"),
               line("P1", iso(10), "1000", "hpa")]
        rep = run(bad)
        self.assertEqual(rep.rejected, [(i, "unit") for i in range(1, 6)])
        self.assertEqual(rep.series, {})


class Ranges(unittest.TestCase):
    def test_bounds_after_conversion(self):
        cases = [
            ("T1", "60.0", "C", True), ("T1", "60.01", "C", False), ("T1", "-60", "C", True),
            ("T1", "140", "F", True), ("T1", "140.1", "F", False), ("T1", "-76", "F", True),
            ("T1", "-76.1", "F", False), ("T1", "333.15", "K", True), ("T1", "333.16", "K", False),
            ("H1", "100", "%", True), ("H1", "100.5", "%", False), ("H1", "-0", "%", True),
            ("H1", "-0.1", "%", False), ("P1", "87", "kPa", True), ("P1", "869.9", "hPa", False),
            ("P1", "108.6", "kPa", False), ("P1", "760", "mmHg", True), ("P1", "600", "mmHg", False),
        ]
        for sensor, value, unit, ok in cases:
            rep = run([line(sensor, iso(10), value, unit)])
            self.assertEqual(rep.rejected, [] if ok else [(1, "range")], (sensor, value, unit))

    def test_conversions(self):
        rep = run([line("T1", iso(10), "50", "F"), line("T2", iso(10), "300", "K"),
                   line("P1", iso(10), "760", "mmHg"), line("P2", iso(10), "101.325", "kPa"),
                   line("T3", iso(10), "98.6", "F")])
        self.assertEqual(rep.series["T1"][0].value, D("10.0"))
        self.assertEqual(rep.series["T2"][0].value, D("26.9"))
        self.assertEqual(rep.series["P1"][0].value, D("1013.3"))
        self.assertEqual(rep.series["P2"][0].value, D("1013.3"))
        self.assertEqual(rep.series["T3"][0].value, D("37.0"))


class SameInstant(unittest.TestCase):
    def test_equal_values_keep_one_silently(self):
        rep = run([line("T1", iso(10), "20.0", "C"),
                   line("T1", "2024-05-01T12:00:00+02:00", "68", "F"),
                   line("T1", iso(10, 30), "21", "C")])
        self.assertEqual(rep.rejected, [])
        self.assertEqual(values(rep, "T1"), [(D("20.5"), "m")])

    def test_conflicts(self):
        rep = run([line("T1", iso(10), "21.1", "C"),
                   line("T1", "2024-05-01T05:30:00-04:30", "70", "F"),
                   line("T2", iso(10), "5", "C"),
                   line("T2", iso(10), "5.0", "C"),
                   line("T2", iso(10), "5.1", "C"),
                   line("T2", iso(10, 5), "7", "C"),
                   line("T3", iso(10), "5", "C"),
                   line("T3", iso(10), "500", "C"),
                   line("T3", iso(10), "5", "K")])
        self.assertEqual(rep.rejected, [(1, "conflict"), (2, "conflict"), (3, "conflict"),
                                        (4, "conflict"), (5, "conflict"), (8, "range"), (9, "range")])
        self.assertEqual(sorted(rep.series), ["T2", "T3"])
        self.assertEqual(values(rep, "T2"), [(D("7.0"), "m")])


class Spikes(unittest.TestCase):
    def test_basic_and_limits(self):
        rep = run([line("T1", iso(10, 0), "20", "C"),
                   line("T1", iso(10, 10), "26", "C"),
                   line("T1", iso(10, 20), "20", "C"),
                   line("T1", iso(10, 30), "25", "C"),
                   line("T1", iso(10, 40), "20", "C"),
                   line("T1", iso(10, 50), "14", "C")])
        self.assertEqual(rep.rejected, [(2, "spike")])
        self.assertEqual(values(rep, "T1"), [(D("19.8"), "m")])

    def test_direction_must_match(self):
        rep = run([line("H1", iso(10, 0), "10", "%"), line("H1", iso(10, 1), "30", "%"),
                   line("H1", iso(10, 2), "50", "%"), line("H1", iso(10, 3), "70", "%")])
        self.assertEqual(rep.rejected, [])

    def test_found_before_removal(self):
        rep = run([line("T1", iso(10, 0), "20", "C"), line("T1", iso(10, 1), "30", "C"),
                   line("T1", iso(10, 2), "20", "C"), line("T1", iso(10, 3), "30", "C"),
                   line("T1", iso(10, 4), "20", "C")])
        self.assertEqual(rep.rejected, [(2, "spike"), (3, "spike"), (4, "spike")])
        self.assertEqual(values(rep, "T1"), [(D("20.0"), "m")])

    def test_time_order_not_line_order_and_outside_window(self):
        rep = run([line("P1", iso(10, 30), "1000", "hPa"),
                   line("P1", iso(10, 10), "1009", "hPa"),
                   line("P1", "2024-05-01T09:50:00Z", "1000", "hPa"),
                   line("P1", iso(11, 30), "1000.5", "hPa")])
        self.assertEqual(rep.rejected, [(2, "spike")])
        self.assertEqual(values(rep, "P1"), [(D("1000.0"), "m")])

    def test_first_and_last_never_spike_and_duplicates_removed_first(self):
        rep = run([line("T1", iso(10, 0), "50", "C"), line("T1", iso(10, 1), "20", "C"),
                   line("T1", iso(10, 1), "68", "F"), line("T1", iso(10, 2), "50", "C")])
        self.assertEqual(rep.rejected, [(2, "spike")])
        rep = run([line("T1", iso(10, 0), "50", "C"), line("T1", iso(10, 1), "20", "C")])
        self.assertEqual(rep.rejected, [])

    def test_conflict_removed_before_spikes(self):
        rep = run([line("T1", iso(10, 0), "20", "C"), line("T1", iso(10, 1), "40", "C"),
                   line("T1", iso(10, 1), "41", "C"), line("T1", iso(10, 2), "20", "C")])
        self.assertEqual(rep.rejected, [(2, "conflict"), (3, "conflict")])

    def test_humidity_and_pressure_limits(self):
        rep = run([line("H1", iso(10, 0), "40", "%"), line("H1", iso(10, 1), "50", "%"),
                   line("H1", iso(10, 2), "40", "%"), line("H1", iso(10, 3), "50.1", "%"),
                   line("H1", iso(10, 4), "40", "%"),
                   line("P1", iso(10, 0), "1000", "hPa"), line("P1", iso(10, 1), "100.81", "kPa"),
                   line("P1", iso(10, 2), "1000", "hPa")])
        self.assertEqual(rep.rejected, [(4, "spike"), (7, "spike")])


class Buckets(unittest.TestCase):
    def test_rounding_half_up(self):
        rep = run([line("T1", iso(10), "20.25", "C"),
                   line("T2", iso(10), "-0.05", "C"),
                   line("T3", iso(10), "0.25", "C"), line("T3", iso(10, 1), "0", "C"),
                   line("T4", iso(10), "-0.04", "C")])
        self.assertEqual(rep.series["T1"][0].value, D("20.3"))
        self.assertEqual(rep.series["T2"][0].value, D("-0.1"))
        self.assertEqual(rep.series["T3"][0].value, D("0.1"))
        self.assertEqual(rep.series["T4"][0].value, D("0.0"))
        self.assertEqual(str(rep.series["T1"][0].value), "20.3")

    def test_boundaries_and_window_timezone(self):
        start = datetime(2024, 5, 1, 12, 0, tzinfo=timezone(timedelta(hours=2)))
        end = datetime(2024, 5, 1, 15, 0, tzinfo=timezone(timedelta(hours=2)))
        rep = run([line("T1", iso(10), "1", "C"), line("T1", iso(10, 59, 59), "2", "C"),
                   line("T1", iso(11), "3", "C"), line("T1", iso(12, 59, 59), "4", "C"),
                   line("T1", iso(13), "5", "C"), line("T1", "2024-05-01T09:59:59Z", "6", "C")],
                  start=start, end=end)
        self.assertEqual(rep.rejected, [])
        self.assertEqual([b.start for b in rep.series["T1"]], [t(10), t(11), t(12)])
        for b in rep.series["T1"]:
            self.assertEqual(b.start.utcoffset(), timedelta(0))
        self.assertEqual(values(rep, "T1"), [(D("1.5"), "m"), (D("3.0"), "m"), (D("4.0"), "m")])

    def test_interpolation(self):
        lines = [line("T1", iso(10), "10", "C"), line("T1", iso(13, 30), "13", "C"),
                 line("T1", iso(18), "20", "C"), line("T1", iso(19), "20.06", "C")]
        rep = run(lines, start=t(9), end=t(21))
        self.assertEqual(values(rep, "T1"), [
            (None, "-"), (D("10.0"), "m"), (D("11.0"), "i"), (D("12.0"), "i"), (D("13.0"), "m"),
            (None, "-"), (None, "-"), (None, "-"), (None, "-"), (D("20.0"), "m"), (D("20.1"), "m"),
            (None, "-")])
        rep = run(lines, start=t(9), end=t(21), max_gap=4)
        self.assertEqual(values(rep, "T1")[5:9], [(D("14.4"), "i"), (D("15.8"), "i"), (D("17.2"), "i"),
                                                   (D("18.6"), "i")])
        rep = run(lines, start=t(9), end=t(21), max_gap=0)
        self.assertEqual([f for _, f in values(rep, "T1")].count("i"), 0)

    def test_interpolation_rounding_uses_rounded_neighbours(self):
        rep = run([line("T1", iso(10), "10.05", "C"), line("T1", iso(12), "10.04", "C"),
                   line("T2", iso(10), "0", "C"), line("T2", iso(13), "1", "C")],
                  end=t(14))
        self.assertEqual(values(rep, "T1")[:3], [(D("10.1"), "m"), (D("10.1"), "i"), (D("10.0"), "m")])
        self.assertEqual(values(rep, "T2"), [(D("0.0"), "m"), (D("0.3"), "i"), (D("0.7"), "i"),
                                             (D("1.0"), "m")])

    def test_series_keys(self):
        rep = run([line("T1", iso(10), "1", "C"), line("P9", iso(10), "1000", "hPa"),
                   line("P10", iso(10), "1000", "hPa"), line("H1", iso(10), "1", "%"),
                   line("H2", iso(9), "1", "%"), line("T0", iso(11), "1", "C")])
        self.assertEqual(list(rep.series), ["H1", "P10", "P9", "T1"])

    def test_first_reason_only_and_sorted(self):
        rep = run([line("T1", iso(10, 0), "20", "C"), line("H1", iso(10), "200", "C"),
                   line("T1", "2024-05-01T10:01:00Z", "99", "C"), "garbage",
                   line("T1", iso(10, 2), "20", "C")])
        self.assertEqual(rep.rejected, [(2, "unit"), (3, "range"), (4, "syntax")])


if __name__ == "__main__":
    unittest.main()
