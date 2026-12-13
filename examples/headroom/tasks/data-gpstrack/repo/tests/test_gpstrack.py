import unittest
from datetime import datetime
from functools import reduce

from gpstrack import parse_track


def sentence(body):
    return f"${body}*{reduce(lambda a, c: a ^ ord(c), body, 0):02X}"


class Smoke(unittest.TestCase):
    def test_one_fix(self):
        track = parse_track(sentence("GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394") + "\n")
        self.assertEqual(track.errors, [])
        (p,) = track.points
        self.assertEqual(p.time, datetime(2094, 3, 23, 12, 35, 19))
        self.assertAlmostEqual(p.lat, 48.1173, places=7)
        self.assertAlmostEqual(p.lon, 11.516666667, places=7)


if __name__ == "__main__":
    unittest.main()
