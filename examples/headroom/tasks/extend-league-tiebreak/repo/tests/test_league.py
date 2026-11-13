import unittest

from leaguetable import League, LeagueError, parse_score, round_robin


def league4():
    lg = League(["Ash", "Birch", "Cedar", "Dale"])
    lg.add_match("m1", 1, "Ash", "Birch")
    lg.add_match("m2", 1, "Cedar", "Dale")
    lg.add_match("m3", 2, "Birch", "Cedar")
    lg.add_match("m4", 2, "Dale", "Ash")
    return lg


class Standings(unittest.TestCase):
    def test_points_and_goals(self):
        lg = league4()
        lg.record("m1", 2, 0)
        lg.record("m2", 1, 1)
        rows = {r.team: r for r in lg.standings()}
        self.assertEqual((rows["Ash"].points, rows["Ash"].goal_difference), (3, 2))
        self.assertEqual((rows["Cedar"].drawn, rows["Dale"].points), (1, 1))
        self.assertEqual(rows["Birch"].lost, 1)

    def test_order_and_positions(self):
        lg = league4()
        lg.record("m1", 1, 0)
        lg.record("m2", 3, 0)
        order = [r.team for r in lg.standings()]
        self.assertEqual(order, ["Cedar", "Ash", "Birch", "Dale"])
        self.assertEqual([r.position for r in lg.standings()], [1, 2, 3, 4])

    def test_form(self):
        lg = league4()
        lg.record("m4", 0, 2)
        lg.record("m1", 1, 1)
        rows = {r.team: r for r in lg.standings()}
        self.assertEqual(rows["Ash"].form, "DW")

    def test_record_twice(self):
        lg = league4()
        lg.record("m1", 1, 0)
        with self.assertRaises(LeagueError):
            lg.record("m1", 2, 0)
        lg.record("m1", 2, 0, overwrite=True)
        self.assertEqual(lg.result("m1").home_goals, 2)

    def test_unknown_match(self):
        with self.assertRaises(KeyError):
            league4().record("nope", 1, 0)


class Helpers(unittest.TestCase):
    def test_parse_score(self):
        self.assertEqual(parse_score(" 3 : 2 "), (3, 2))
        with self.assertRaises(ValueError):
            parse_score("3-")

    def test_round_robin_pairs(self):
        matches = round_robin(["A", "B", "C", "D", "E"])
        pairs = {frozenset(m.teams()) for m in matches}
        self.assertEqual(len(pairs), 10)
        self.assertEqual(len(matches), 10)


if __name__ == "__main__":
    unittest.main()
