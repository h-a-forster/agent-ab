import unittest
from datetime import date, datetime

from timetable import Departure, departures, parse

TEXT = """
TRIPS 1 2
Central  06:10  07:00
Harbour  06:30  07:20
"""


class Smoke(unittest.TestCase):
    def test_departures(self):
        tt = parse(TEXT)
        self.assertEqual(departures(tt, "Central", date(2024, 5, 6)),
                         [Departure(datetime(2024, 5, 6, 6, 10), 1, "Harbour"),
                          Departure(datetime(2024, 5, 6, 7, 0), 2, "Harbour")])


if __name__ == "__main__":
    unittest.main()
