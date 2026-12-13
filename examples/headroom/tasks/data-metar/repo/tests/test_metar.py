import unittest
from datetime import date, datetime

from metar import Layer, Wind, decode


class Smoke(unittest.TestCase):
    def test_basic(self):
        obs = decode("METAR EGLL 091250Z 24010KT 9999 FEW040 15/09 Q1013", date(2024, 5, 9))
        self.assertEqual(obs.station, "EGLL")
        self.assertEqual(obs.time, datetime(2024, 5, 9, 12, 50))
        self.assertEqual(obs.wind, Wind(240, 10, None, None))
        self.assertEqual(obs.clouds, (Layer("FEW", 4000, None),))
        self.assertEqual((obs.visibility, obs.temperature, obs.dew_point, obs.pressure, obs.category),
                         (10000, 15, 9, 1013, "VFR"))


if __name__ == "__main__":
    unittest.main()
