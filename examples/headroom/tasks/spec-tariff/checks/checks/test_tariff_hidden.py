import unittest

from tariff import Bill, TariffError, bill

FLAT = {"bands": [{"name": "all", "from": "00:00", "to": "24:00", "rate": "20"}]}
DN = [{"name": "day", "from": "06:00", "to": "22:00", "rate": "30"},
      {"name": "night", "from": "22:00", "to": "06:00", "rate": "10"}]
ABC = [{"name": "A", "from": "00:00", "to": "08:00", "rate": "10"},
       {"name": "B", "from": "08:00", "to": "16:00", "rate": "20"},
       {"name": "C", "from": "16:00", "to": "24:00", "rate": "40"}]
H = 60
D = 1440


class Splitting(unittest.TestCase):
    def test_flat(self):
        b = bill(FLAT, [(0, 60, 1500)], 1)
        self.assertIsInstance(b, Bill)
        self.assertEqual(b.total_cents, 30)
        self.assertEqual(b.wh_by_band, {"all": 1500})
        self.assertEqual(b.days_capped, [])
        self.assertEqual(b.unmetered_minutes, D - 60)
        self.assertIs(b.minimum_applied, False)

    def test_band_boundary_and_wrap(self):
        b = bill({"bands": DN}, [(21 * H, 23 * H, 1200)], 1)
        self.assertEqual(b.wh_by_band, {"day": 600, "night": 600})
        self.assertEqual(b.total_cents, 24)

    def test_wrap_band_early_morning(self):
        b = bill({"bands": DN}, [(5 * H, 7 * H, 100)], 1)
        self.assertEqual(b.wh_by_band, {"day": 50, "night": 50})

    def test_largest_remainder(self):
        p = {"bands": ABC}
        self.assertEqual(bill(p, [(7 * H, 17 * H, 7)], 1).wh_by_band, {"A": 1, "B": 5, "C": 1})
        self.assertEqual(bill(p, [(7 * H, 17 * H, 8)], 1).wh_by_band, {"A": 1, "B": 6, "C": 1})
        self.assertEqual(bill(p, [(7 * H, 17 * H, 1)], 1).wh_by_band, {"A": 0, "B": 1, "C": 0})

    def test_remainder_tie_goes_to_earlier_piece(self):
        p = {"bands": ABC}
        self.assertEqual(bill(p, [(7 * H + 30, 8 * H + 30, 1)], 1).wh_by_band,
                         {"A": 1, "B": 0, "C": 0})
        self.assertEqual(bill(p, [(7 * H + 30, 8 * H + 30, 3)], 1).wh_by_band,
                         {"A": 2, "B": 1, "C": 0})
        self.assertEqual(bill(p, [(15 * H + 50, 16 * H + 10, 5)], 1).wh_by_band,
                         {"A": 0, "B": 3, "C": 2})

    def test_pieces_split_at_midnight_same_band(self):
        # night band on both days; 3 Wh over 30+30 minutes -> 2 on day 0, 1 on day 1
        p = {"bands": DN, "daily_cap": "0.025"}
        b = bill(p, [(D - 30, D + 30, 3)], 2)
        self.assertEqual(b.wh_by_band, {"day": 0, "night": 3})
        # day 0: 2 Wh * 10 / 1000 = 0.02 (not above cap); day 1: 0.01
        self.assertEqual(b.days_capped, [])
        p["daily_cap"] = "0.015"
        self.assertEqual(bill(p, [(D - 30, D + 30, 3)], 2).days_capped, [0])

    def test_reading_order_irrelevant(self):
        rs = [(5 * H, 7 * H, 100), (0, 60, 10), (22 * H, 23 * H, 40)]
        a = bill({"bands": DN}, rs, 1)
        b = bill({"bands": DN}, list(reversed(rs)), 1)
        self.assertEqual(a, b)


class Weekend(unittest.TestCase):
    def test_weekend_pseudo_band(self):
        p = {"bands": ABC, "weekend_rate": "5"}
        b = bill(p, [(5 * D, 5 * D + 120, 1000), (6 * D + 600, 6 * D + 660, 400),
                     (7 * D, 7 * D + 60, 100)], 8)
        self.assertEqual(list(b.wh_by_band), ["A", "B", "C", "weekend"])
        self.assertEqual(b.wh_by_band, {"A": 100, "B": 0, "C": 0, "weekend": 1400})
        self.assertEqual(b.total_cents, 8)  # 1400*5/1000 = 7 + 100*10/1000 = 1

    def test_friday_into_saturday(self):
        p = {"bands": ABC, "weekend_rate": "0"}
        b = bill(p, [(5 * D - 60, 5 * D + 60, 200)], 7)
        self.assertEqual(b.wh_by_band, {"A": 0, "B": 0, "C": 100, "weekend": 100})
        self.assertEqual(b.total_cents, 4)

    def test_no_weekend_key_without_rate(self):
        b = bill({"bands": ABC}, [(5 * D, 5 * D + 60, 100)], 7)
        self.assertEqual(b.wh_by_band, {"A": 100, "B": 0, "C": 0})

    def test_saturday_into_sunday_are_two_pieces(self):
        p = {"bands": ABC, "weekend_rate": "1000", "daily_cap": "0.5"}
        b = bill(p, [(6 * D - 30, 6 * D + 30, 3)], 7)
        self.assertEqual(b.days_capped, [5, 6])
        self.assertEqual(b.total_cents, 1)


class Charging(unittest.TestCase):
    def test_free_allowance_is_chronological(self):
        p = {"bands": DN, "free_wh": 500}
        rs = [(12 * H, 13 * H, 400), (0, 60, 400)]
        self.assertEqual(bill(p, rs, 1).total_cents, 9)

    def test_free_allowance_within_reading_by_piece_time(self):
        p = {"bands": DN, "free_wh": 300}
        # 21:00-23:00: 600 Wh day (first), 600 Wh night
        self.assertEqual(bill(p, [(21 * H, 23 * H, 1200)], 1).total_cents, 15)
        p["free_wh"] = 5000
        b = bill(p, [(21 * H, 23 * H, 1200)], 1)
        self.assertEqual(b.total_cents, 0)
        self.assertEqual(b.wh_by_band, {"day": 600, "night": 600})

    def test_free_allowance_spans_days(self):
        p = {"bands": FLAT["bands"], "free_wh": 150}
        rs = [(D + 10, D + 20, 100), (10, 20, 100)]
        self.assertEqual(bill(p, rs, 2).total_cents, 1)  # 50 Wh charged at 20 -> 1 cent

    def test_daily_cap(self):
        p = {"bands": DN, "daily_cap": "10"}
        b = bill(p, [(21 * H, 23 * H, 1200), (D + 600, D + 660, 100)], 2)
        self.assertEqual(b.days_capped, [0])
        self.assertEqual(b.total_cents, 13)

    def test_cap_equal_is_not_capped(self):
        p = {"bands": DN, "daily_cap": "24"}
        b = bill(p, [(21 * H, 23 * H, 1200)], 1)
        self.assertEqual(b.days_capped, [])
        self.assertEqual(b.total_cents, 24)

    def test_cap_applies_after_free_allowance(self):
        p = {"bands": DN, "daily_cap": "10", "free_wh": 500}
        b = bill(p, [(21 * H, 23 * H, 1200)], 1)
        # day 100*30 + 600*10 -> 3 + 6 = 9 cents, below the cap
        self.assertEqual(b.days_capped, [])
        self.assertEqual(b.total_cents, 9)

    def test_standing_every_day_and_half_even(self):
        self.assertEqual(bill({"bands": DN, "standing": "12.5"}, [], 1).total_cents, 12)
        self.assertEqual(bill({"bands": DN, "standing": "12.5"}, [], 3).total_cents, 38)
        b = bill({"bands": DN, "standing": "10"}, [(0, 10, 100)], 4)
        self.assertEqual(b.total_cents, 41)

    def test_round_once_at_end(self):
        self.assertEqual(bill({"bands": DN, "standing": "0.3"}, [], 2).total_cents, 1)
        p = {"bands": FLAT["bands"]}
        rs = [(d * D, d * D + 1, 20) for d in range(3)]  # 0.4 cents per day
        self.assertEqual(bill(p, rs, 3).total_cents, 1)

    def test_half_even_on_energy(self):
        p = {"bands": [{"name": "x", "from": "00:00", "to": "24:00", "rate": "0.5"}]}
        self.assertEqual(bill(p, [(0, 1, 1000)], 1).total_cents, 0)
        self.assertEqual(bill(p, [(0, 1, 3000)], 1).total_cents, 2)
        self.assertEqual(bill(p, [(0, 1, 5000)], 1).total_cents, 2)
        self.assertEqual(bill(p, [(0, 1, 5001)], 1).total_cents, 3)

    def test_minimum(self):
        b = bill(dict(FLAT, minimum_cents=50), [(0, 60, 1500)], 1)
        self.assertEqual((b.total_cents, b.minimum_applied), (50, True))
        b = bill(dict(FLAT, minimum_cents=30), [(0, 60, 1500)], 1)
        self.assertEqual((b.total_cents, b.minimum_applied), (30, False))

    def test_minimum_compares_rounded_total(self):
        p = {"bands": DN, "standing": "29.5", "minimum_cents": 30}
        b = bill(p, [], 1)  # 29.5 rounds to 30 (half-even), not below the minimum
        self.assertEqual((b.total_cents, b.minimum_applied), (30, False))

    def test_unmetered(self):
        b = bill({"bands": DN}, [(0, 60, 0), (100, 200, 5), (200, 201, 0)], 2)
        self.assertEqual(b.unmetered_minutes, 2 * D - 161)
        self.assertEqual(bill({"bands": DN}, [], 3).unmetered_minutes, 3 * D)


class Validation(unittest.TestCase):
    def bad(self, plan=None, readings=(), days=1):
        with self.assertRaises(TariffError):
            bill(plan if plan is not None else {"bands": DN}, list(readings), days)

    def test_error_is_value_error(self):
        self.assertTrue(issubclass(TariffError, ValueError))

    def test_plan_keys(self):
        self.bad({"bands": DN, "colour": "red"})
        self.bad({"standing": "1"})
        self.bad({"bands": []})

    def test_band_coverage(self):
        self.bad({"bands": [{"name": "a", "from": "00:00", "to": "23:59", "rate": "1"}]})
        self.bad({"bands": [{"name": "a", "from": "00:00", "to": "12:00", "rate": "1"},
                            {"name": "b", "from": "11:00", "to": "24:00", "rate": "1"}]})
        self.bad({"bands": [{"name": "a", "from": "06:00", "to": "06:00", "rate": "1"}]})
        self.bad({"bands": DN + [{"name": "z", "from": "23:00", "to": "23:30", "rate": "1"}]})

    def test_times(self):
        def one(f, t):
            return {"bands": [{"name": "a", "from": f, "to": t, "rate": "1"}]}
        self.bad(one("24:00", "24:00"))
        self.bad({"bands": [{"name": "a", "from": "24:00", "to": "12:00", "rate": "1"},
                            {"name": "b", "from": "12:00", "to": "24:00", "rate": "1"}]})
        self.bad(one("00:00", "24:30"))
        self.bad(one("0:00", "24:00"))
        self.bad(one("00:00", "25:00"))
        self.bad(one("00:60", "24:00"))
        # a 24h band written as wrap is fine only if it covers the day exactly once
        bill(one("00:00", "24:00"), [], 1)
        bill({"bands": [{"name": "a", "from": "12:00", "to": "06:00", "rate": "1"},
                        {"name": "b", "from": "06:00", "to": "12:00", "rate": "1"}]}, [], 1)

    def test_names_and_values(self):
        dn = [dict(b) for b in DN]
        dn[1]["name"] = "day"
        self.bad({"bands": dn})
        dn[1]["name"] = "weekend"
        self.bad({"bands": dn})
        dn[1]["name"] = ""
        self.bad({"bands": dn})
        dn = [dict(b) for b in DN]
        dn[0]["rate"] = "-1"
        self.bad({"bands": dn})
        dn[0]["rate"] = "cheap"
        self.bad({"bands": dn})
        self.bad({"bands": DN, "standing": "-0.5"})
        self.bad({"bands": DN, "free_wh": -1})
        self.bad({"bands": DN, "free_wh": True})
        self.bad({"bands": DN, "minimum_cents": 1.5})
        self.bad({"bands": DN, "daily_cap": "x"})
        self.bad({"bands": DN, "weekend_rate": "-2"})

    def test_readings(self):
        self.bad(readings=[(0, 0, 1)])
        self.bad(readings=[(-1, 5, 1)])
        self.bad(readings=[(0, D + 1, 1)])
        self.bad(readings=[(0, 10, -1)])
        self.bad(readings=[(0, 10, 1), (9, 20, 1)])
        self.bad(readings=[(50, 60, 1), (0, 100, 1)])
        bill({"bands": DN}, [(0, 10, 1), (10, 20, 1)], 1)
        bill({"bands": DN}, [(0, 2 * D, 1)], 2)

    def test_days(self):
        self.bad(days=0)
        self.bad(days=True)


if __name__ == "__main__":
    unittest.main()
