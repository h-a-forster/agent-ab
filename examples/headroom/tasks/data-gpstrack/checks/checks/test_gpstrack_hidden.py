import math
import unittest
from datetime import datetime
from functools import reduce

from gpstrack import Segment, parse_track


def cs(body):
    return f"{reduce(lambda a, c: a ^ ord(c), body, 0):02X}"


def s(body, lower=False):
    c = cs(body)
    return f"${body}*{c.lower() if lower else c}"


def rmc(t, lat="4807.0000", lon="01131.0000", status="A", speed="10.0", course="90.0", d="150624",
        ns="N", ew="E"):
    return s(f"GPRMC,{t},{status},{lat},{ns},{lon},{ew},{speed},{course},{d}")


def gga(t, lat="4807.0000", lon="01131.0000", fix="1", sats="08", hdop="0.9", alt="545.4", ns="N", ew="E"):
    return s(f"GPGGA,{t},{lat},{ns},{lon},{ew},{fix},{sats},{hdop},{alt}")


def track(lines):
    return parse_track("\n".join(lines) + "\n")


def lat_of(minutes):
    return 48 + (7 + minutes) / 60


def hav(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(h))


def T(h, m, s_, us=0, day=15):
    return datetime(2024, 6, day, h, m, s_, us)


class Fields(unittest.TestCase):
    def test_rmc_point(self):
        tr = track([rmc("123519.5", "4807.038", "01131.000", speed="022.4", course="084.4", d="230394")])
        (p,) = tr.points
        self.assertEqual(p.time, datetime(2094, 3, 23, 12, 35, 19, 500000))
        self.assertAlmostEqual(p.lat, 48.1173, delta=1e-7)
        self.assertAlmostEqual(p.lon, 11 + 31 / 60, delta=1e-7)
        self.assertEqual((p.speed, p.course, p.alt, p.sats, p.hdop), (22.4, 84.4, None, None, None))

    def test_hemispheres_and_limits(self):
        tr = track([rmc("000000", "3352.1234", "15112.5", ns="S", ew="W", speed="", course="")])
        (p,) = tr.points
        self.assertAlmostEqual(p.lat, -(33 + 52.1234 / 60), delta=1e-7)
        self.assertAlmostEqual(p.lon, -(151 + 12.5 / 60), delta=1e-7)
        self.assertEqual((p.speed, p.course), (None, None))
        tr = track([rmc("000000", "9000.0", "18000.0")])
        self.assertEqual(len(tr.points), 1)

    def test_field_syntax(self):
        bad = [rmc("1235"), rmc("246000"), rmc("123560"), rmc("123519.1234"), rmc("123519", status="X"),
               rmc("123519", lat="807.038"), rmc("123519", lat="4860.000"), rmc("123519", lat="9000.001"),
               rmc("123519", lon="1131.000"), rmc("123519", lon="18000.5"), rmc("123519", lat="4807"),
               rmc("123519", ns="E"), rmc("123519", ew="N"), rmc("123519", speed="-1"), rmc("123519", speed="1."),
               rmc("123519", d="310224"), rmc("123519", d="1506240"),
               gga("123519", fix="9"), gga("123519", fix=""), gga("123519", sats="123"), gga("123519", hdop=""),
               gga("123519", alt=""), gga("123519", alt="+5"), s("GPRMC,123519,A,4807.0,N,01131.0,E,1,1"),
               s("GPGGA,123519,4807.0,N,01131.0,E,1,08,0.9,545.4,M")]
        tr = track(bad)
        self.assertEqual(tr.errors, [(i, "syntax") for i in range(1, len(bad) + 1)])
        self.assertEqual(tr.points, [])

    def test_shape_and_checksum(self):
        good = rmc("120000")
        lines = ["garbage", good[:-3] + "*00", good[:-1], "GPRMC,1*00", good.replace("*", "*x"),
                 "  " + good.lower()[0] + good[1:-2] + good[-2:].lower() + "  ", s("GPGSV,1,1,04"),
                 s("GPXYZ"), "$GPGSV,1,1,04*00"]
        tr = track(lines)
        self.assertEqual(tr.errors, [(1, "syntax"), (2, "checksum"), (3, "syntax"), (4, "syntax"), (5, "syntax"),
                                     (9, "checksum")])
        self.assertEqual(len(tr.points), 1)


class Acceptance(unittest.TestCase):
    def test_void_fix0_quality_nodate(self):
        lines = [gga("115959"),                                # 1 nodate
                 gga("115959", sats="3"),                      # 2 quality before nodate
                 rmc("120000", status="V"),                    # 3 ignored, not current RMC
                 gga("120001"),                                # 4 still nodate
                 rmc("120002"),                                # 5 point
                 gga("120003", fix="0", sats="0"),             # 6 ignored
                 gga("120004", sats="03"),                     # 7 quality
                 gga("120005", hdop="5.1"),                    # 8 quality
                 gga("120006", hdop="5.0", sats="4", lat="4807.0010")]  # 9 ok
        tr = track(lines)
        self.assertEqual(tr.errors, [(1, "nodate"), (2, "quality"), (4, "nodate"), (7, "quality"), (8, "quality")])
        self.assertEqual([p.time for p in tr.points], [T(12, 0, 2), T(12, 0, 6)])
        self.assertEqual((tr.points[1].sats, tr.points[1].hdop, tr.points[1].alt), (4, 5.0, 545.4))

    def test_gga_after_midnight_and_current_rmc(self):
        lines = [rmc("235950", d="150624"), gga("235955", lat="4807.0010"), gga("000005", lat="4807.0020"),
                 rmc("000010", d="160624", lat="4807.0030"), gga("000015", lat="4807.0040")]
        tr = track(lines)
        self.assertEqual(tr.errors, [])
        self.assertEqual([p.time for p in tr.points],
                         [T(23, 59, 50), T(23, 59, 55), T(0, 0, 5, day=16), T(0, 0, 10, day=16), T(0, 0, 15, day=16)])


class Merging(unittest.TestCase):
    def test_same_timestamp_merges(self):
        lines = [rmc("120000", lat="4807.0000", speed="10.0", course="90.0"),
                 gga("120000", lat="4807.5000", alt="-12.5", sats="8", hdop="0.9"),
                 gga("120010", lat="4807.0100", alt="546", sats="7", hdop="1.2"),
                 rmc("120010", lat="4807.0200", speed="", course="5"),
                 rmc("120000", lat="4808.0000", speed="99.0", course="1.0"),
                 gga("120010", lat="4807.0300", alt="1", sats="12", hdop="0.5")]
        tr = track(lines)
        self.assertEqual(tr.errors, [])
        a, b = tr.points
        self.assertAlmostEqual(a.lat, lat_of(0), delta=1e-7)
        self.assertEqual((a.speed, a.course, a.alt, a.sats, a.hdop), (10.0, 90.0, -12.5, 8, 0.9))
        self.assertAlmostEqual(b.lat, lat_of(0.01), delta=1e-7)
        self.assertEqual((b.speed, b.course, b.alt, b.sats, b.hdop), (None, 5.0, 546.0, 7, 1.2))

    def test_merge_targets_earlier_point_even_out_of_order(self):
        lines = [rmc("120000", speed="", course=""), rmc("120010", lat="4807.0100"),
                 rmc("120000", lat="4807.0050", speed="5.0", course="")]
        tr = track(lines)
        self.assertEqual(tr.errors, [])
        self.assertEqual([(p.speed, p.course) for p in tr.points], [(5.0, None), (10.0, 90.0)])
        self.assertAlmostEqual(tr.points[0].lat, lat_of(0), delta=1e-7)

    def test_gga_earlier_than_rmc_is_next_day(self):
        lines = [rmc("120010"), gga("120005", lat="4807.0010"), gga("120010", alt="3")]
        tr = track(lines)
        self.assertEqual(tr.errors, [])
        self.assertEqual([(p.time, p.alt) for p in tr.points], [(T(12, 0, 10), 3.0), (T(12, 0, 5, day=16), 545.4)])


class Cleaning(unittest.TestCase):
    def test_order_and_jump(self):
        lines = [rmc("120000", lat="4807.0000"),                  # 1 kept
                 rmc("120010", lat="4807.0100"),                  # 2 kept
                 rmc("120005", lat="4807.0050"),                  # 3 order
                 rmc("120010.5", lat="4807.0101"),                # 4 kept (later by 0.5 s)
                 rmc("120100", lat="4817.0100"),                  # 5 jump (18.5 km in 50 s)
                 rmc("120200", lat="4808.0101"),                  # 6 1853 m in 109.5 s: ok
                 rmc("120150", lat="4808.0101"),                  # 7 order
                 rmc("120220", lat="4810.0000")]                  # 8 3.7 km in 20 s: jump
        tr = track(lines)
        self.assertEqual(tr.errors, [(3, "order"), (5, "jump"), (7, "order"), (8, "jump")])
        self.assertEqual([p.time for p in tr.points], [T(12, 0, 0), T(12, 0, 10), T(12, 0, 10, 500000), T(12, 2, 0)])

    def test_jump_compares_with_last_kept(self):
        lines = [rmc("120000", lat="4807.0000"), rmc("120001", lat="4808.0000"), rmc("120030", lat="4808.0000"),
                 rmc("120100", lat="4807.0000")]
        tr = track(lines)
        self.assertEqual(tr.errors, [(2, "jump")])
        self.assertEqual(len(tr.points), 3)


class Segments(unittest.TestCase):
    def test_split_and_distance(self):
        lines = [rmc("120000", lat="4807.0000"),
                 rmc("120030", lat="4807.0100"),
                 rmc("120130", lat="4807.0300", lon="01131.0200"),   # gap exactly 60 s
                 rmc("120231", lat="4807.0400"),                     # gap 61 s: new segment
                 rmc("120240", lat="4807.0500"),
                 rmc("121000", lat="4807.0600")]                     # new segment, single point
        tr = track(lines)
        self.assertEqual(tr.errors, [])
        lon0, lon1 = 11 + 31 / 60, 11 + 31.02 / 60
        d1 = hav(lat_of(0), lon0, lat_of(0.01), lon0) + hav(lat_of(0.01), lon0, lat_of(0.03), lon1)
        d2 = hav(lat_of(0.04), lon0, lat_of(0.05), lon0)
        segs = tr.segments
        self.assertEqual([(g.start, g.end, g.points) for g in segs],
                         [(T(12, 0, 0), T(12, 1, 30), 3), (T(12, 2, 31), T(12, 2, 40), 2), (T(12, 10, 0), T(12, 10, 0), 1)])
        self.assertAlmostEqual(segs[0].distance, d1, delta=0.1)
        self.assertAlmostEqual(segs[1].distance, d2, delta=0.1)
        self.assertEqual(segs[2].distance, 0)
        self.assertAlmostEqual(d2, 18.53, delta=0.01)

    def test_dropped_points_do_not_split_or_count(self):
        lines = [rmc("120000"), rmc("120050", lat="4830.0000"), rmc("120100", lat="4807.0100")]
        tr = track(lines)
        self.assertEqual(tr.errors, [(2, "jump")])
        (seg,) = tr.segments
        self.assertEqual(seg.points, 2)
        self.assertAlmostEqual(seg.distance, hav(lat_of(0), 11 + 31 / 60, lat_of(0.01), 11 + 31 / 60), delta=0.1)

    def test_empty(self):
        tr = parse_track("\n  \n")
        self.assertEqual((tr.points, tr.segments, tr.errors), ([], [], []))


if __name__ == "__main__":
    unittest.main()
