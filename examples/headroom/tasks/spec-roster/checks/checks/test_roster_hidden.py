import unittest

from roster import Roster, RosterError, Shift, Worker, build

X = frozenset({"x"})


def W(id, max_hours=100, max_shifts=10, seniority=0, lead=False, unavailable=(), preferred=(),
      skills=X):
    return Worker(id, frozenset(skills), max_hours, max_shifts, seniority, lead,
                  frozenset(unavailable), frozenset(preferred))


def S(id, day, start, end, need=1, lead=False, skill="x"):
    return Shift(id, day, start, end, skill, need, lead)


class Ordering(unittest.TestCase):
    def test_preference_first(self):
        r = build([W("ann", seniority=10), W("bob", preferred=[0])], [S("s", 0, 8, 16)])
        self.assertEqual(r.assignments, {"s": ["bob"]})

    def test_preference_beats_fewer_hours(self):
        ws = [W("ann"), W("bob", preferred=[1])]
        r = build(ws, [S("s1", 0, 8, 16), S("s2", 1, 8, 16)])
        self.assertEqual(r.assignments, {"s1": ["ann"], "s2": ["bob"]})
        r = build(ws, [S("s1", 1, 0, 8), S("s2", 2, 8, 16)])
        self.assertEqual(r.assignments, {"s1": ["bob"], "s2": ["ann"]})
        r = build([W("ann"), W("bob", preferred=[0, 1])], [S("s1", 0, 8, 16), S("s2", 1, 8, 16)])
        self.assertEqual(r.assignments, {"s1": ["bob"], "s2": ["bob"]})

    def test_fewest_hours(self):
        r = build([W("a"), W("b")], [S("s1", 0, 8, 16), S("s2", 1, 8, 12), S("s3", 2, 8, 16),
                                     S("s4", 3, 8, 10)])
        self.assertEqual(r.assignments, {"s1": ["a"], "s2": ["b"], "s3": ["b"], "s4": ["a"]})
        self.assertEqual(r.hours, {"a": 10, "b": 12})

    def test_seniority_then_id(self):
        r = build([W("x", seniority=1), W("y", seniority=5)], [S("s", 0, 8, 9)])
        self.assertEqual(r.assignments["s"], ["y"])
        r = build([W("b9"), W("b10")], [S("s", 0, 8, 9)])
        self.assertEqual(r.assignments["s"], ["b10"])
        r = build([W("x", seniority=-1), W("y", seniority=-3)], [S("s", 0, 8, 9, need=2)])
        self.assertEqual(r.assignments["s"], ["x", "y"])

    def test_processing_order(self):
        r = build([W("p"), W("q")], [S("z", 0, 8, 12), S("a", 0, 8, 12), S("m", 0, 6, 7)])
        self.assertEqual(r.assignments, {"z": [], "a": ["q"], "m": ["p"]})
        self.assertEqual(r.unfilled, [("z", 1, "short")])

    def test_hours_updated_between_slots(self):
        r = build([W("a"), W("b"), W("c", seniority=9)],
                  [S("s0", 0, 0, 4), S("s1", 2, 8, 12, need=3)])
        self.assertEqual(r.assignments["s0"], ["c"])
        self.assertEqual(r.assignments["s1"], ["a", "b", "c"])


class Eligibility(unittest.TestCase):
    def test_rest_exactly_eleven(self):
        r = build([W("w")], [S("s1", 0, 0, 8), S("s2", 0, 19, 24)])
        self.assertEqual(r.assignments, {"s1": ["w"], "s2": ["w"]})
        r = build([W("w")], [S("s1", 0, 0, 8), S("s2", 0, 18, 24)])
        self.assertEqual(r.assignments, {"s1": ["w"], "s2": []})
        self.assertEqual(r.unfilled, [("s2", 1, "short")])

    def test_rest_across_midnight(self):
        r = build([W("w")], [S("s1", 0, 16, 24), S("s2", 1, 11, 15), S("s3", 2, 1, 5)])
        self.assertEqual(r.assignments, {"s1": ["w"], "s2": ["w"], "s3": []})

    def test_week_does_not_wrap(self):
        r = build([W("w")], [S("s1", 6, 20, 24), S("s2", 0, 0, 4)])
        self.assertEqual(r.assignments, {"s1": ["w"], "s2": ["w"]})

    def test_limits(self):
        r = build([W("w", max_hours=12)], [S("a", 0, 0, 8), S("b", 1, 0, 4), S("c", 2, 0, 1)])
        self.assertEqual(r.assignments, {"a": ["w"], "b": ["w"], "c": []})
        r = build([W("w", max_shifts=2)], [S("a", 0, 0, 1), S("b", 1, 0, 1), S("c", 2, 0, 1)])
        self.assertEqual(r.assignments, {"a": ["w"], "b": ["w"], "c": []})
        r = build([W("w", max_shifts=0)], [S("a", 0, 0, 1)])
        self.assertEqual(r.unfilled, [("a", 1, "short")])

    def test_skill_and_unavailable(self):
        ws = [W("a", unavailable=[0]), W("b", skills={"y"}), W("c", skills={"x", "y"})]
        r = build(ws, [S("s", 0, 8, 9, need=2), S("t", 1, 8, 9, skill="y", need=2)])
        self.assertEqual(r.assignments, {"s": ["c"], "t": ["b", "c"]})
        self.assertEqual(r.unfilled, [("s", 1, "short")])

    def test_bans_both_directions(self):
        ws = [W("a"), W("b"), W("c")]
        self.assertEqual(build(ws, [S("s", 0, 8, 9, need=2)], [("a", "b")]).assignments["s"],
                         ["a", "c"])
        self.assertEqual(build(ws, [S("s", 0, 8, 9, need=2)], [("b", "a")]).assignments["s"],
                         ["a", "c"])
        r = build(ws, [S("s", 0, 8, 9, need=3)], [("c", "a")])
        self.assertEqual(r.assignments["s"], ["a", "b"])
        self.assertEqual(r.unfilled, [("s", 1, "short")])

    def test_consecutive_days(self):
        shifts = [S(f"d{d}", d, 8, 9) for d in range(7)]
        r = build([W("w"), W("v", seniority=-1)], shifts)
        got = {k: v for k, v in r.assignments.items()}
        # alternation by hours keeps both under the limit
        self.assertEqual(got, {"d0": ["w"], "d1": ["v"], "d2": ["w"], "d3": ["v"], "d4": ["w"],
                               "d5": ["v"], "d6": ["w"]})
        r = build([W("w")], shifts)
        self.assertEqual([k for k, v in r.assignments.items() if v], ["d0", "d1", "d2", "d3", "d5", "d6"])
        self.assertEqual(r.unfilled, [("d4", 1, "short")])

    def test_consecutive_days_fill_gap(self):
        # two shifts on day 0 count as one day
        r = build([W("w")], [S("a", 0, 1, 2), S("a2", 0, 20, 21), S("b", 1, 8, 9),
                             S("c", 2, 8, 9), S("d", 3, 8, 9)])
        self.assertEqual(r.assignments["d"], ["w"])
        r = build([W("w")], [S("x", 6, 1, 2), S("a", 0, 1, 2), S("b", 1, 1, 2), S("c", 2, 1, 2),
                             S("d", 3, 1, 2), S("e", 5, 1, 2)])
        self.assertEqual(r.assignments, {"x": ["w"], "a": ["w"], "b": ["w"], "c": ["w"],
                                         "d": ["w"], "e": ["w"]})

    def test_ban_only_same_shift(self):
        ws = [W("a"), W("b")]
        r = build(ws, [S("s", 0, 8, 9), S("t", 0, 8, 9)], [("a", "b")])
        self.assertEqual(r.assignments, {"s": ["a"], "t": ["b"]})


class Leads(unittest.TestCase):
    def test_first_slot_lead(self):
        ws = [W("a", preferred=[0]), W("b", lead=True), W("c", seniority=3)]
        r = build(ws, [S("s", 0, 8, 9, need=3, lead=True)])
        self.assertEqual(r.assignments["s"], ["b", "a", "c"])
        self.assertEqual(r.unfilled, [])

    def test_lead_ordering(self):
        ws = [W("a", lead=True), W("b", lead=True, seniority=2), W("c")]
        r = build(ws, [S("s", 0, 8, 9, need=2, lead=True)])
        self.assertEqual(r.assignments["s"], ["b", "a"])

    def test_no_lead(self):
        ws = [W("a"), W("b", lead=True, unavailable=[0]), W("c")]
        r = build(ws, [S("s", 0, 8, 9, need=3, lead=True), S("t", 0, 8, 9, need=1)])
        self.assertEqual(r.assignments, {"s": [], "t": ["a"]})
        self.assertEqual(r.unfilled, [("s", 3, "nolead")])
        self.assertEqual(r.hours, {"a": 1, "b": 0, "c": 0})

    def test_lead_then_short(self):
        ws = [W("a", lead=True), W("b")]
        r = build(ws, [S("s", 0, 8, 9, need=4, lead=True)])
        self.assertEqual(r.assignments["s"], ["a", "b"])
        self.assertEqual(r.unfilled, [("s", 2, "short")])


class Validation(unittest.TestCase):
    def test_result_type(self):
        r = build([], [])
        self.assertIsInstance(r, Roster)
        self.assertEqual((r.assignments, r.unfilled, r.hours), ({}, [], {}))

    def test_errors(self):
        good_w, good_s = [W("a")], [S("s", 0, 8, 9)]
        cases = [
            ([W("a"), W("a")], good_s, ()), ([W("")], good_s, ()),
            (good_w, [S("s", 0, 1, 2), S("s", 1, 1, 2)], ()), (good_w, [S("", 0, 1, 2)], ()),
            (good_w, [S("s", 7, 1, 2)], ()), (good_w, [S("s", -1, 1, 2)], ()),
            (good_w, [S("s", 0, 2, 2)], ()), (good_w, [S("s", 0, 3, 2)], ()),
            (good_w, [S("s", 0, 0, 25)], ()), (good_w, [S("s", 0, -1, 2)], ()),
            (good_w, [S("s", 0, 1, 2, need=0)], ()), (good_w, [S("s", True, 1, 2)], ()),
            ([W("a", max_hours=-1)], good_s, ()), ([W("a", max_shifts=-1)], good_s, ()),
            ([W("a", max_hours=True)], good_s, ()), ([W("a", unavailable=[7])], good_s, ()),
            ([W("a", preferred=[-1])], good_s, ()), (good_w, good_s, [("a", "z")]),
            (good_w, good_s, [("a", "a")]), (good_w, [S("s", 0, 1, 2, need=1.0)], ()),
        ]
        for ws, ss, bans in cases:
            with self.subTest(ws=ws, ss=ss, bans=bans), self.assertRaises(RosterError):
                build(ws, ss, bans)

    def test_error_type(self):
        self.assertTrue(issubclass(RosterError, ValueError))


if __name__ == "__main__":
    unittest.main()
