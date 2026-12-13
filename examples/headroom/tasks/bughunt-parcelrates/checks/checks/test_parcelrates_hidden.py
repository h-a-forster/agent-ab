import unittest
from decimal import Decimal as D

from parcelrates import (SURCHARGES, InvalidInput, NotShippable, Piece, RateCard, RateError, Shipment, UnknownZone,
                         ZoneChart, actual_weight_lb, billable_weight, compare, dim_weight, dimensions_in, is_oversize,
                         length_plus_girth, needs_additional_handling, postal_prefix, quote, rated_actual_weight,
                         surcharges_for)


def chart():
    return ZoneChart([("100", "199", 2), ("200", "299", 3), ("300", "349", 5), ("400", "400", 7)],
                     remote=[("990", "995"), ("400", "400")])


def card(fuel="10", minimum=0, name="ground"):
    zones = {2: [900, 1000, 1100, 1200], 3: [1000, 1200, 1400, 1600], 5: [1500, 1700, 1900, 2100],
             7: [3000, 3300, 3600, 3900]}
    return RateCard(name, zones, {2: 100, 3: 150, 5: 200, 7: 300}, minimum=minimum, fuel_percent=fuel)


SMALL = Piece(1, 6, 6, 6)


# ------------------------------------------------------------------ bug 1: sides round up
class SidesRoundUp(unittest.TestCase):
    def test_symptom_dim_weight(self):
        p = Piece(3, "20.3", 14, 10)
        self.assertEqual(dimensions_in(p), (21, 14, 10))
        self.assertEqual(dim_weight(p), 22)
        self.assertEqual(billable_weight(p), 22)

    def test_whole_sides_unchanged(self):
        p = Piece(3, 20, 14, 10)
        self.assertEqual(dimensions_in(p), (20, 14, 10))
        self.assertEqual(dim_weight(p), 21)
        self.assertEqual(dimensions_in(Piece(1, "12.0", 12, "12.00")), (12, 12, 12))
        self.assertEqual(dim_weight(Piece(1, 12, 12, 12)), 0)

    def test_metric_sides(self):
        p = Piece(1, 29, 29, 31, units="metric")
        self.assertEqual(dimensions_in(p), (13, 12, 12))
        self.assertEqual(dim_weight(p), 14)
        self.assertEqual(billable_weight(p), 14)
        self.assertEqual(dimensions_in(Piece(1, "50.8", "25.4", 127, units="metric")), (50, 20, 10))

    def test_additional_handling_by_size(self):
        p = Piece(10, "48.2", 10, 10)
        self.assertTrue(needs_additional_handling(p))
        self.assertEqual(surcharges_for(p), [("AHS", 1850)])
        self.assertFalse(needs_additional_handling(Piece(10, 48, 10, 10)))
        self.assertEqual(surcharges_for(Piece(10, 40, "30.1", 5)), [("AHS", 1850)])
        self.assertEqual(surcharges_for(Piece(10, 40, 30, 5)), [])
        q = quote(Shipment([p], "15000"), card(fuel=0), chart())
        self.assertEqual(q.lines, (("BASE#1", 4400), ("AHS#1", 1850), ("FUEL", 0)))

    def test_oversize_and_limits(self):
        p = Piece(10, 40, 25, "20.1")
        self.assertEqual(length_plus_girth(p), 132)
        self.assertTrue(is_oversize(p))
        self.assertEqual(billable_weight(p), 152)
        self.assertEqual(surcharges_for(p), [("OVS", 9500)])
        self.assertFalse(is_oversize(Piece(10, 40, 25, 20)))
        with self.assertRaises(NotShippable):
            billable_weight(Piece(10, "108.2", 5, 5))
        self.assertEqual(billable_weight(Piece(10, 108, 5, 5)), 20)


# ------------------------------------------------------------------ bug 2: inclusive ranges
class InclusiveRanges(unittest.TestCase):
    def test_symptom(self):
        self.assertEqual(chart().zone_for("34999"), 5)
        self.assertEqual(chart().zone_for("19950"), 2)

    def test_single_prefix_range(self):
        self.assertEqual(chart().zone_for("40012"), 7)
        self.assertTrue(chart().is_remote("40012"))
        with self.assertRaises(UnknownZone):
            chart().zone_for("40100")

    def test_remote_upper_bound(self):
        c = ZoneChart([("900", "999", 8)], remote=[("990", "995")])
        self.assertTrue(c.is_remote("99599"))
        self.assertTrue(c.is_remote("99000"))
        self.assertFalse(c.is_remote("99600"))
        self.assertFalse(c.is_remote("98999"))

    def test_quote_and_compare(self):
        q = quote(Shipment([SMALL], "34901"), card(fuel=0), chart())
        self.assertEqual(q.zone, 5)
        self.assertEqual(q.total, 1500)
        q = quote(Shipment([SMALL], "99510"), card(fuel=0), ZoneChart([("990", "999", 2)], remote=[("990", "995")]))
        self.assertEqual(q.lines, (("BASE#1", 900), ("RAS", 1200), ("FUEL", 0)))
        self.assertEqual(compare(Shipment([SMALL], "29999"), [card(fuel=0)], chart()), [("ground", 1000)])

    def test_bounds_and_gaps(self):
        c = chart()
        self.assertEqual(c.zone_for("10000"), 2)
        self.assertEqual(c.zone_for("20000"), 3)
        self.assertEqual(c.zone_for(" 30099 "), 5)
        with self.assertRaises(UnknownZone):
            c.zone_for("35000")
        with self.assertRaises(UnknownZone):
            c.zone_for("09999")
        with self.assertRaises(InvalidInput):
            ZoneChart([("100", "199", 2), ("199", "250", 3)])
        with self.assertRaises(InvalidInput):
            ZoneChart([("200", "100", 2)])
        ZoneChart([("100", "199", 2), ("200", "250", 3)])


# ------------------------------------------------------------------ bug 3: fuel once per shipment
class FuelOnce(unittest.TestCase):
    def odd_card(self):
        return RateCard("odd", {2: [1005, 1105]}, {2: 100}, fuel_percent="8.5")

    def test_symptom(self):
        q = quote(Shipment([SMALL, SMALL], "15000"), self.odd_card(), chart())
        self.assertEqual(q.fuel, 171)
        self.assertEqual(q.total, 2181)
        self.assertEqual(q.lines[-1], ("FUEL", 171))

    def test_three_pieces_with_surcharges(self):
        pieces = [SMALL, Piece(55, 20, 10, 10), SMALL]
        q = quote(Shipment(pieces, "99300", residential=True), self.odd_card(),
                  ZoneChart([("993", "993", 2)], remote=[("993", "993")]))
        # transport 1005 + (1105 + 53 * 100) + 1005 = 8415, surcharges 1850 + 525 + 1200 = 3575
        self.assertEqual(q.transport, 8415)
        self.assertEqual(q.surcharges, 3575)
        self.assertEqual(q.fuel, 1019)       # 11990 * 8.5% = 1019.15
        self.assertEqual(q.total, 13009)

    def test_half_cent_rounds_up(self):
        c = RateCard("half", {2: [1010]}, {2: 10}, fuel_percent="2.5")
        q = quote(Shipment([SMALL, SMALL, SMALL], "15000"), c, chart())
        self.assertEqual(q.fuel, 76)         # 3030 * 2.5% = 75.75
        q = quote(Shipment([SMALL], "15000", residential=True), RateCard("h", {2: [1005]}, {2: 1},
                                                                        fuel_percent="10"), chart())
        self.assertEqual(q.fuel, 153)        # 1530 * 10% = 153

    def test_compare_uses_shipment_fuel(self):
        other = RateCard("budget", {2: [100]}, {2: 0}, minimum=2181)
        s = Shipment([SMALL, SMALL], "15000")
        self.assertEqual(compare(s, [self.odd_card(), other], chart()), [("budget", 2181), ("odd", 2181)])


# ------------------------------------------------------------------ bug 4: oversize replaces AHS
class OversizeReplacesHandling(unittest.TestCase):
    def test_symptom(self):
        p = Piece(60, 50, 25, 20)
        self.assertTrue(is_oversize(p))
        self.assertEqual(surcharges_for(p), [("OVS", 9500)])

    def test_quote_lines(self):
        long_thin = Piece(10, 100, 8, 8)
        self.assertEqual(billable_weight(long_thin), 90)
        q = quote(Shipment([Piece(55, 20, 10, 10), long_thin], "15000"), card(fuel=0), chart())
        self.assertEqual(q.lines, (("BASE#1", 6300), ("AHS#1", 1850), ("BASE#2", 9800), ("OVS#2", 9500),
                                   ("FUEL", 0)))
        self.assertEqual(q.surcharges, 11350)
        self.assertEqual(q.weights, (55, 90))
        self.assertEqual(q.total, 6300 + 1850 + 9800 + 9500)

    def test_handling_rules_unchanged(self):
        self.assertTrue(needs_additional_handling(Piece(D("50.01"), 10, 10, 10)))
        self.assertFalse(needs_additional_handling(Piece(50, 10, 10, 10)))
        self.assertTrue(needs_additional_handling(Piece("22.7", 10, 10, 10, units="metric")))
        self.assertFalse(needs_additional_handling(Piece("22.67", 10, 10, 10, units="metric")))
        self.assertEqual(surcharges_for(Piece(51, 10, 10, 10)), [("AHS", 1850)])
        self.assertEqual(surcharges_for(Piece(10, 40, 30, 28)), [("OVS", 9500)])


# ------------------------------------------------------------------ bug 5: metric weight converted first
class MetricWeight(unittest.TestCase):
    def test_symptom(self):
        p = Piece("2.3", 10, 10, 10, units="metric")
        self.assertEqual(actual_weight_lb(p), D("5.070626"))
        self.assertEqual(rated_actual_weight(p), 6)
        self.assertEqual(billable_weight(p), 6)

    def test_more_weights(self):
        self.assertEqual(rated_actual_weight(Piece("4.5", 10, 10, 10, units="metric")), 10)
        self.assertEqual(rated_actual_weight(Piece(1, 10, 10, 10, units="metric")), 3)
        self.assertEqual(rated_actual_weight(Piece("0.2", 10, 10, 10, units="metric")), 1)

    def test_quote_and_compare(self):
        s = Shipment([Piece("2.3", 10, 10, 10, units="metric")], "15000")
        q = quote(s, card(fuel=0), chart())
        self.assertEqual(q.weights, (6,))
        self.assertEqual(q.lines[0], ("BASE#1", 1400))
        self.assertEqual(compare(s, [card(fuel=0)], chart()), [("ground", 1400)])


# ------------------------------------------------------------------ regression
class Regression(unittest.TestCase):
    def test_imperial_weight(self):
        self.assertEqual(rated_actual_weight(Piece("2.01", 5, 5, 5)), 3)
        self.assertEqual(rated_actual_weight(Piece(7, 5, 5, 5)), 7)
        self.assertEqual(rated_actual_weight(Piece(2.5, 5, 5, 5)), 3)
        self.assertEqual(actual_weight_lb(Piece("7.25", 5, 5, 5)), D("7.25"))

    def test_dim_threshold(self):
        self.assertEqual(dim_weight(Piece(1, 13, 12, 12)), 14)
        self.assertEqual(billable_weight(Piece(20, 13, 12, 12)), 20)

    def test_hard_limits(self):
        with self.assertRaises(NotShippable):
            billable_weight(Piece(10, 60, 30, 24))      # 60 + 108 = 168 > 165
        billable_weight(Piece(10, 60, 30, 22))          # 164
        with self.assertRaises(NotShippable):
            billable_weight(Piece("150.01", 10, 10, 10))
        self.assertEqual(billable_weight(Piece(150, 10, 10, 10)), 150)
        self.assertTrue(issubclass(NotShippable, RateError))

    def test_base_rate(self):
        c = card()
        self.assertEqual(c.base_rate(3, 1), 1000)
        self.assertEqual(c.base_rate(3, 4), 1600)
        self.assertEqual(c.base_rate(3, 7), 1600 + 3 * 150)
        with self.assertRaises(UnknownZone):
            c.base_rate(9, 1)
        with self.assertRaises(InvalidInput):
            c.base_rate(3, 0)

    def test_residential_and_remote_once(self):
        q = quote(Shipment([SMALL, SMALL, SMALL], "99100", residential=True), card(fuel=0),
                  ZoneChart([("990", "999", 2)], remote=[("990", "999")]))
        self.assertEqual(q.lines, (("BASE#1", 900), ("BASE#2", 900), ("BASE#3", 900), ("RES", 525),
                                   ("RAS", 1200), ("FUEL", 0)))
        self.assertEqual(q.surcharges, 1725)
        self.assertEqual(q.total, 4425)

    def test_minimum(self):
        q = quote(Shipment([SMALL], "15000"), card(fuel="10", minimum=1500), chart())
        self.assertEqual(q.lines, (("BASE#1", 900), ("FUEL", 90), ("MIN", 510)))
        self.assertEqual((q.fuel, q.total), (90, 1500))
        q = quote(Shipment([SMALL], "15000"), card(fuel="10", minimum=990), chart())
        self.assertEqual(q.lines[-1], ("FUEL", 90))
        self.assertEqual(q.total, 990)

    def test_single_piece_fuel(self):
        q = quote(Shipment([Piece(3, 10, 10, 10)], "20100", residential=True), card(fuel="7.5"), chart())
        self.assertEqual(q.fuel, 144)       # (1400 + 525) * 7.5% = 144.375
        self.assertEqual(q.total, 2069)
        self.assertEqual(q.service, "ground")

    def test_compare(self):
        express = RateCard("express", {2: [1000], 5: [2000]}, {2: 500, 5: 500})
        s = Shipment([Piece(2, 5, 5, 5)], "15000")
        self.assertEqual(compare(s, [card(fuel=0), express], chart()), [("ground", 1000), ("express", 1500)])
        tie = RateCard("aaa", {2: [1000]}, {2: 0})
        self.assertEqual(compare(s, [card(fuel=0), tie], chart()), [("aaa", 1000), ("ground", 1000)])
        self.assertEqual(compare(Shipment([SMALL], "20000"), [express, card(fuel=0)], chart()), [("ground", 1000)])
        with self.assertRaises(UnknownZone):
            compare(Shipment([SMALL], "50000"), [card()], chart())

    def test_inputs(self):
        with self.assertRaises(InvalidInput):
            Shipment([], "15000")
        with self.assertRaises(InvalidInput):
            Piece(1, 1, 1, 1, units="stone")
        with self.assertRaises(InvalidInput):
            postal_prefix("1500A")
        self.assertEqual(postal_prefix("01234"), 12)
        self.assertEqual(SURCHARGES, {"AHS": 1850, "OVS": 9500, "RES": 525, "RAS": 1200})


if __name__ == "__main__":
    unittest.main()
