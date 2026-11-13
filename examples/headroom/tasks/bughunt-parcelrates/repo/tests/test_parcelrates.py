import unittest

from parcelrates import (InvalidInput, NotShippable, Piece, RateCard, Shipment, UnknownZone, ZoneChart,
                         billable_weight, compare, dim_weight, dimensions_in, quote, rated_actual_weight,
                         surcharges_for)

CHART = ZoneChart([("100", "199", 2), ("200", "299", 3), ("300", "349", 5)], remote=[("990", "999")])
GROUND = RateCard("ground", {2: [900, 1000, 1100], 3: [1000, 1200, 1400], 5: [1500, 1700, 1900]},
                  {2: 100, 3: 150, 5: 200}, minimum=1000, fuel_percent="10")


class PieceTests(unittest.TestCase):
    def test_rounding(self):
        self.assertEqual(rated_actual_weight(Piece("2.2", 10, 10, 10)), 3)
        self.assertEqual(rated_actual_weight(Piece(4, 10, 10, 10)), 4)
        self.assertEqual(dimensions_in(Piece(1, "10.6", 20, "12.5")), (20, 13, 11))
        self.assertEqual(dimensions_in(Piece(1, "25.4", "50.8", 10, units="metric")), (20, 10, 4))

    def test_dim_weight(self):
        self.assertEqual(dim_weight(Piece(1, 12, 12, 12)), 0)
        self.assertEqual(dim_weight(Piece(1, 20, 14, 10)), 21)
        self.assertEqual(billable_weight(Piece(3, 20, 14, 10)), 21)
        self.assertEqual(billable_weight(Piece(30, 20, 14, 10)), 30)

    def test_oversize(self):
        p = Piece(10, 40, 30, 28)
        self.assertEqual(surcharges_for(p), [("OVS", 9500)])
        self.assertEqual(billable_weight(p), 242)

    def test_limits(self):
        with self.assertRaises(NotShippable):
            billable_weight(Piece(10, 110, 10, 10))
        with self.assertRaises(InvalidInput):
            Piece(0, 1, 1, 1)


class ZoneTests(unittest.TestCase):
    def test_lookup(self):
        self.assertEqual(CHART.zone_for("15012"), 2)
        self.assertEqual(CHART.zone_for("30000"), 5)
        self.assertTrue(CHART.is_remote("99012"))
        with self.assertRaises(UnknownZone):
            CHART.zone_for("50000")
        with self.assertRaises(InvalidInput):
            CHART.zone_for("1234")


class QuoteTests(unittest.TestCase):
    def test_single_piece(self):
        q = quote(Shipment([Piece("1.5", 10, 8, 4)], "20500", residential=True), GROUND, CHART)
        self.assertEqual(q.zone, 3)
        self.assertEqual(q.weights, (2,))
        self.assertEqual(q.lines, (("BASE#1", 1200), ("RES", 525), ("FUEL", 173)))
        self.assertEqual(q.total, 1898)

    def test_extra_pounds_and_minimum(self):
        self.assertEqual(GROUND.base_rate(2, 5), 1300)
        q = quote(Shipment([Piece(1, 5, 5, 5)], "10000"), GROUND, CHART)
        self.assertEqual(q.lines, (("BASE#1", 900), ("FUEL", 90), ("MIN", 10)))
        self.assertEqual(q.total, 1000)

    def test_compare(self):
        express = RateCard("express", {2: [2000], 3: [2500]}, {2: 300, 3: 300}, fuel_percent="10")
        s = Shipment([Piece(2, 10, 10, 10)], "15000")
        self.assertEqual(compare(s, [express, GROUND], CHART), [("ground", 1100), ("express", 2530)])
        far = Shipment([Piece(2, 10, 10, 10)], "31000")
        self.assertEqual(compare(far, [express, GROUND], CHART), [("ground", 1870)])


if __name__ == "__main__":
    unittest.main()
