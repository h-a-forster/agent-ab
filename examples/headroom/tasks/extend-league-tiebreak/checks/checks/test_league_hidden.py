import unittest

from leaguetable import League, LeagueError, Result, parse_score, round_robin


def league4():
    lg = League(["Ash", "Birch", "Cedar", "Dale"])
    lg.add_match("m1", 1, "Ash", "Birch")
    lg.add_match("m2", 1, "Cedar", "Dale")
    lg.add_match("m3", 2, "Birch", "Cedar")
    lg.add_match("m4", 2, "Dale", "Ash")
    return lg


def make(teams, games, **kw):
    """games: (id, round, home, away, hg, ag) with hg None for unplayed."""
    lg = League(teams, **kw)
    for mid, rnd, home, away, hg, ag in games:
        lg.add_match(mid, rnd, home, away)
        if hg is not None:
            lg.record(mid, hg, ag)
    return lg


def res(lg, mid):
    r = lg.result(mid)
    return (r.home_goals, r.away_goals, r.awarded)


def order(lg):
    return [r.team for r in lg.standings()]


def rows(lg):
    return {r.team: r for r in lg.standings()}


class Existing(unittest.TestCase):
    def test_points_and_goals(self):
        lg = league4()
        lg.record("m1", 2, 0)
        lg.record("m2", 1, 1)
        r = rows(lg)
        self.assertEqual((r["Ash"].points, r["Ash"].goal_difference), (3, 2))
        self.assertEqual((r["Cedar"].drawn, r["Dale"].points), (1, 1))
        self.assertEqual(r["Birch"].lost, 1)
        self.assertEqual(r["Birch"].played, 1)

    def test_order_and_positions(self):
        lg = league4()
        lg.record("m1", 1, 0)
        lg.record("m2", 3, 0)
        self.assertEqual(order(lg), ["Cedar", "Ash", "Birch", "Dale"])
        self.assertEqual([r.position for r in lg.standings()], [1, 2, 3, 4])

    def test_form(self):
        lg = league4()
        lg.record("m4", 0, 2)
        lg.record("m1", 1, 1)
        self.assertEqual(rows(lg)["Ash"].form, "DW")

    def test_record_twice(self):
        lg = league4()
        lg.record("m1", 1, 0)
        with self.assertRaises(LeagueError):
            lg.record("m1", 2, 0)
        lg.record("m1", 2, 0, overwrite=True)
        self.assertEqual(lg.result("m1").home_goals, 2)
        self.assertIs(lg.result("m1").awarded, False)

    def test_unknown_match_and_bad_goals(self):
        lg = league4()
        with self.assertRaises(KeyError):
            lg.record("nope", 1, 0)
        with self.assertRaises(ValueError):
            lg.record("m1", -1, 0)
        with self.assertRaises(TypeError):
            lg.record("m1", True, 0)
        self.assertIsNone(lg.result("m1"))

    def test_helpers(self):
        self.assertEqual(parse_score(" 3 : 2 "), (3, 2))
        with self.assertRaises(ValueError):
            parse_score("3-")
        matches = round_robin(["A", "B", "C", "D", "E"])
        self.assertEqual(len({frozenset(m.teams()) for m in matches}), 10)
        self.assertEqual(Result(2, 1).awarded, False)

    def test_plain_table_text_unchanged(self):
        lg = league4()
        lg.record("m1", 2, 1)
        lg.record("m2", 0, 0)
        expected = (
            "Pos  Team    P  W  D  L  GF  GA   GD  Pts  Form\n"
            "  1  Ash     1  1  0  0   2   1   +1    3  W\n"
            "  2  Cedar   1  0  1  0   0   0   +0    1  D\n"
            "  3  Dale    1  0  1  0   0   0   +0    1  D\n"
            "  4  Birch   1  0  0  1   1   2   -1    0  L\n"
        )
        self.assertEqual(lg.table_text(), expected)


class NewRowFields(unittest.TestCase):
    def test_defaults_and_away_goals(self):
        lg = league4()
        lg.record("m1", 2, 3)
        lg.record("m4", 1, 4)
        r = rows(lg)
        self.assertEqual(r["Birch"].away_goals, 3)
        self.assertEqual(r["Ash"].away_goals, 4)
        self.assertEqual(r["Dale"].away_goals, 0)
        for row in r.values():
            self.assertEqual((row.fair_play, row.deducted), (0, 0))
            self.assertIsNone(row.group)


class HeadToHead(unittest.TestCase):
    def test_h2h_points_beat_goal_difference(self):
        lg = make(["A", "B", "C", "D"], [
            ("1", 1, "A", "B", 1, 0),
            ("2", 2, "B", "C", 6, 0),
            ("3", 3, "C", "D", 0, 0),
        ])
        self.assertEqual(order(lg), ["A", "B", "D", "C"])

    def test_h2h_goal_difference(self):
        lg = make(["A", "B", "C"], [
            ("1", 1, "A", "B", 1, 0),
            ("2", 2, "B", "A", 3, 1),
            ("3", 3, "A", "C", 9, 0),
        ])
        # A 6 points, B 3: give B three more with a win over C
        lg.add_match("4", 4, "C", "B")
        lg.record("4", 0, 1)
        self.assertEqual(order(lg), ["B", "A", "C"])

    def test_h2h_goals_scored(self):
        lg = make(["A", "B", "C", "D"], [
            ("1", 1, "A", "B", 3, 2),
            ("2", 2, "B", "C", 1, 0),
            ("3", 3, "C", "A", 2, 1),
            ("4", 4, "A", "D", 1, 0),
            ("5", 4, "B", "D", 1, 0),
            ("6", 5, "C", "D", 5, 0),
        ])
        self.assertEqual(order(lg), ["A", "B", "C", "D"])

    def test_h2h_away_goals(self):
        lg = make(["A", "B", "C"], [
            ("1", 1, "A", "B", 2, 1),
            ("2", 2, "B", "A", 1, 0),
            ("3", 3, "A", "C", 5, 0),
            ("4", 3, "B", "C", 1, 0),
        ])
        self.assertEqual(order(lg), ["B", "A", "C"])

    def test_recursive_subset(self):
        lg = make(["A", "B", "C", "D"], [
            ("1", 1, "C", "B", 0, 1),
            ("2", 2, "A", "B", 2, 1),
            ("3", 3, "A", "C", 1, 2),
            ("4", 4, "A", "D", 1, 0),
            ("5", 4, "B", "D", 1, 0),
            ("6", 5, "C", "D", 5, 0),
        ])
        self.assertEqual(order(lg), ["A", "B", "C", "D"])

    def test_recursive_subset_falls_back_to_overall(self):
        # A beats B and C; B and C never meet, so the {B, C} mini-table separates no one.
        lg = make(["A", "B", "C", "D", "E"], [
            ("1", 1, "A", "B", 1, 0),
            ("2", 2, "A", "C", 1, 0),
            ("3", 3, "B", "D", 1, 0),
            ("4", 3, "C", "E", 1, 0),
            ("5", 4, "E", "B", 0, 1),
            ("6", 4, "D", "C", 0, 3),
        ])
        r = rows(lg)
        self.assertEqual((r["A"].points, r["B"].points, r["C"].points), (6, 6, 6))
        # mini {A,B,C}: A first; B and C level on all four, and {B,C} have not met
        self.assertEqual(order(lg), ["A", "C", "B", "E", "D"])

    def test_overall_criteria_when_h2h_level(self):
        # B and C drew 1-1 twice: level head to head, so overall criteria decide.
        base = [
            ("1", 1, "B", "C", 1, 1),
            ("2", 2, "C", "B", 1, 1),
        ]
        lg = make(["A", "B", "C"], base + [("3", 3, "A", "B", 0, 2), ("4", 3, "A", "C", 0, 1)])
        self.assertEqual(order(lg), ["B", "C", "A"])  # goal difference
        lg = make(["A", "B", "C"], base + [("3", 3, "A", "B", 1, 3), ("4", 3, "A", "C", 0, 2)])
        self.assertEqual(order(lg), ["B", "C", "A"])  # goals scored
        lg = make(["A", "B", "C"], base + [("3", 3, "A", "B", 0, 2), ("4", 3, "C", "A", 2, 0)])
        self.assertEqual(order(lg), ["B", "C", "A"])  # away goals
        lg = make(["A", "B", "C"], base + [("3", 3, "A", "B", 0, 2), ("4", 3, "A", "C", 0, 2)])
        self.assertEqual(order(lg), ["B", "C", "A"])  # name
        lg.book("B", yellow=1)
        self.assertEqual(order(lg), ["C", "B", "A"])  # fair play before name

    def test_three_way_not_played(self):
        lg = make(["Kite", "Jay", "Ibis", "Hawk"], [
            ("1", 1, "Kite", "Hawk", 2, 0),
            ("2", 2, "Jay", "Hawk", 2, 0),
            ("3", 3, "Hawk", "Ibis", 0, 3),
        ])
        self.assertEqual(order(lg), ["Ibis", "Jay", "Kite", "Hawk"])

    def test_custom_points_in_mini_table(self):
        lg = make(["W", "X", "Y", "Z"], [
            ("1", 1, "X", "Z", 1, 0),
            ("2", 2, "Z", "X", 3, 0),
            ("3", 3, "Y", "Z", 0, 0),
            ("4", 4, "Z", "Y", 0, 0),
            ("5", 5, "X", "W", 1, 0),
            ("6", 5, "Y", "W", 1, 0),
        ], win=2, draw=1, loss=0)
        r = rows(lg)
        self.assertEqual((r["X"].points, r["Y"].points, r["Z"].points), (4, 4, 4))
        # mini with 2/1/0: Z 4, X 2, Y 2; then mini goal difference Y 0 > X -2
        self.assertEqual(order(lg), ["Z", "Y", "X", "W"])


class Deductions(unittest.TestCase):
    def test_deduct_points_and_negative(self):
        lg = league4()
        lg.record("m1", 1, 0)
        lg.deduct("Ash", 2)
        lg.deduct("Ash", 3)
        r = rows(lg)
        self.assertEqual((r["Ash"].points, r["Ash"].deducted), (-2, 5))
        self.assertEqual(order(lg)[-1], "Ash")

    def test_h2h_ignores_deductions(self):
        lg = make(["A", "B"], [
            ("1", 1, "A", "B", 1, 0),
            ("2", 2, "B", "A", 0, 1),
            ("3", 3, "B", "A", 5, 0),
        ])
        lg.deduct("A", 3)
        r = rows(lg)
        self.assertEqual((r["A"].points, r["B"].points), (3, 3))
        self.assertEqual(order(lg), ["A", "B"])

    def test_deduction_creates_tie(self):
        lg = make(["A", "B", "C"], [
            ("1", 1, "A", "B", 0, 1),
            ("2", 2, "A", "C", 4, 0),
            ("3", 3, "C", "B", 0, 0),
        ])
        # A 3, B 4, C 1 -> deduct 1 from B: A and B level on 3, B won the meeting
        lg.deduct("B", 1)
        self.assertEqual(order(lg), ["B", "A", "C"])

    def test_validation(self):
        lg = league4()
        for bad in (0, -1, True, 1.0, "2"):
            with self.assertRaises(ValueError):
                lg.deduct("Ash", bad)
        with self.assertRaises(KeyError):
            lg.deduct("Nobody", 1)
        self.assertEqual(rows(lg)["Ash"].deducted, 0)


class Awards(unittest.TestCase):
    def test_award_home_and_away(self):
        lg = league4()
        lg.award("m1", "Ash")
        lg.award("m2", "Dale")
        self.assertEqual(res(lg, "m1"), (3, 0, True))
        self.assertEqual(res(lg, "m2"), (0, 3, True))
        r = rows(lg)
        self.assertEqual((r["Ash"].won, r["Ash"].goals_for, r["Ash"].points, r["Ash"].form),
                         (1, 3, 3, "W"))
        self.assertEqual((r["Birch"].lost, r["Birch"].goals_against, r["Birch"].played),
                         (1, 3, 1))
        self.assertEqual((r["Dale"].goals_for, r["Dale"].away_goals, r["Dale"].points),
                         (3, 0, 3))
        self.assertEqual(r["Cedar"].form, "L")

    def test_double_forfeit(self):
        lg = make(["A", "B", "C"], [("1", 1, "A", "B", None, None),
                                    ("2", 2, "C", "A", 1, 1)], loss=1)
        lg.award("1", None)
        self.assertEqual(res(lg, "1"), (0, 0, True))
        r = rows(lg)
        self.assertEqual((r["A"].lost, r["A"].drawn, r["B"].lost, r["B"].drawn), (1, 1, 1, 0))
        self.assertEqual((r["A"].played, r["B"].played), (2, 1))
        self.assertEqual(r["B"].points, 1)
        self.assertEqual(r["A"].points, 2)
        self.assertEqual(r["A"].form, "LD")
        self.assertEqual(r["B"].goals_for + r["B"].goals_against, 0)

    def test_award_replaces_and_record_rules(self):
        lg = league4()
        lg.record("m1", 0, 2)
        lg.award("m1", "Ash")
        self.assertEqual(res(lg, "m1"), (3, 0, True))
        with self.assertRaises(LeagueError):
            lg.record("m1", 1, 1)
        with self.assertRaises(LeagueError):
            lg.record_score("m1", "1-1")
        self.assertTrue(lg.result("m1").awarded)
        lg.record_score("m1", "1-1", overwrite=True)
        self.assertEqual(res(lg, "m1"), (1, 1, False))
        lg.award("m1", None)
        lg.clear("m1")
        self.assertIsNone(lg.result("m1"))

    def test_award_validation(self):
        lg = league4()
        lg.record("m1", 1, 0)
        with self.assertRaises(KeyError):
            lg.award("nope", "Ash")
        with self.assertRaises(LeagueError):
            lg.award("m1", "Cedar")
        self.assertEqual(res(lg, "m1"), (1, 0, False))

    def test_awarded_goals_not_away_goals_in_h2h(self):
        lg = make(["A", "B", "C"], [
            ("1", 1, "A", "B", None, None),
            ("2", 2, "B", "A", 0, 3),
            ("3", 3, "A", "C", 1, 0),
            ("4", 3, "B", "C", 2, 0),
        ])
        lg.award("1", "B")
        r = rows(lg)
        self.assertEqual((r["A"].points, r["B"].points), (6, 6))
        self.assertEqual((r["A"].away_goals, r["B"].away_goals), (3, 0))
        self.assertEqual(order(lg), ["A", "B", "C"])

    def test_double_forfeit_in_h2h(self):
        lg = make(["A", "B", "C"], [
            ("1", 1, "A", "B", None, None),
            ("2", 2, "B", "A", 0, 0),
            ("3", 3, "C", "B", 0, 1),
            ("4", 4, "C", "A", 0, 1),
            ("5", 5, "B", "C", 2, 1),
        ])
        lg.award("1", None)
        # A: L, D, W = 4; B: L, D, W, W = 7 -> deduct 3 to level them
        lg.deduct("B", 3)
        r = rows(lg)
        self.assertEqual((r["A"].points, r["B"].points), (4, 4))
        # h2h: one double forfeit and one 0-0 draw -> level on all four -> overall GD: B +2, A +1
        self.assertEqual(order(lg)[:2], ["B", "A"])


class Fairplay(unittest.TestCase):
    def test_book_accumulates(self):
        lg = league4()
        lg.book("Ash", yellow=2)
        lg.book("Ash", red=1)
        lg.book("Ash", 1, 1)
        self.assertEqual(rows(lg)["Ash"].fair_play, 9)

    def test_validation(self):
        lg = league4()
        for kw in ({"yellow": -1}, {"red": -1}, {"yellow": True}, {"red": 1.5}):
            with self.assertRaises(ValueError):
                lg.book("Ash", **kw)
        with self.assertRaises(KeyError):
            lg.book("Nobody", yellow=1)
        self.assertEqual(rows(lg)["Ash"].fair_play, 0)

    def test_fewer_points_first(self):
        lg = league4()
        lg.book("Ash", yellow=3)
        lg.book("Birch", red=1)
        lg.book("Cedar", yellow=4)
        self.assertEqual(order(lg), ["Dale", "Ash", "Birch", "Cedar"])


class Split(unittest.TestCase):
    def setUp(self):
        self.lg = make(["P", "Q", "R", "S"], [
            ("1", 1, "P", "Q", 1, 0),
            ("2", 1, "Q", "R", 5, 0),
            ("3", 2, "R", "P", None, None),
            ("4", 2, "S", "R", None, None),
            ("5", 3, "S", "P", None, None),
        ])

    def test_groups_fixed_and_ordered(self):
        lg = self.lg
        self.assertEqual(order(lg), ["P", "Q", "S", "R"])
        lg.split([2, 2])
        lg.record("4", 0, 4)
        lg.record("5", 0, 3)
        r = lg.standings()
        self.assertEqual([x.team for x in r], ["P", "Q", "R", "S"])
        lg.record("3", 4, 0)
        r = lg.standings()
        # R now has 6 points, more than Q, but stays in group 2
        self.assertEqual([x.team for x in r], ["P", "Q", "R", "S"])
        self.assertEqual([x.group for x in r], [1, 1, 2, 2])
        self.assertEqual([x.position for x in r], [1, 2, 3, 4])
        self.assertEqual((r[1].points, r[2].points), (3, 6))

    def test_membership_ignores_later_changes(self):
        lg = self.lg
        lg.split((2, 2))
        lg.record("1", 0, 9, overwrite=True)
        lg.deduct("P", 10)
        self.assertEqual(order(lg), ["Q", "P", "S", "R"])

    def test_ties_only_within_group(self):
        lg = self.lg
        lg.split([2, 2])
        lg.record("3", 1, 0)
        r = rows(lg)
        self.assertEqual((r["P"].points, r["Q"].points, r["R"].points), (3, 3, 3))
        self.assertEqual(order(lg), ["P", "Q", "R", "S"])

    def test_three_groups(self):
        lg = make(list("ABCDEF"), [("1", 1, "A", "B", 1, 0), ("2", 1, "C", "D", 2, 0)])
        lg.split([1, 3, 2])
        self.assertEqual([x.group for x in lg.standings()], [1, 2, 2, 2, 3, 3])
        self.assertEqual(order(lg), ["C", "A", "E", "F", "B", "D"])

    def test_validation(self):
        lg = self.lg
        for bad in ([4], [2, 1], [3, 0, 1], [2, 2.0], [1, 1, 1, 1, 1], "22"):
            with self.assertRaises(ValueError):
                lg.split(bad)
        self.assertIsNone(lg.standings()[0].group)
        lg.split([3, 1])
        with self.assertRaises(LeagueError):
            lg.split([3, 1])
        self.assertEqual([x.group for x in lg.standings()], [1, 1, 1, 2])


class Render(unittest.TestCase):
    def test_deductions_and_split(self):
        lg = league4()
        lg.record("m1", 2, 1)
        lg.record("m2", 0, 0)
        lg.deduct("Cedar", 1)
        lg.deduct("Ash", 12)
        lg.split([2, 2])
        lg.record("m3", 1, 1)
        expected = (
            "Pos  Team    P  W  D  L  GF  GA   GD  Pts  Form\n"
            "  1  Cedar   2  0  2  0   1   1   +0   1*  DD\n"
            "  2  Dale    1  0  1  0   0   0   +0    1  D\n"
            "-----------------------------------------------\n"
            "  3  Birch   2  0  1  1   2   3   -1    1  LD\n"
            "  4  Ash     1  1  0  0   2   1   +1  -9*  W\n"
            "* Cedar: 1 point deducted\n"
            "* Ash: 12 points deducted\n"
        )
        self.assertEqual(lg.table_text(), expected)


if __name__ == "__main__":
    unittest.main()
