import unittest

from league import LeagueError, Row, standings


def order(text):
    return [r.team for r in standings(text)]


class Parsing(unittest.TestCase):
    def test_whitespace_comments_crlf(self):
        text = "# season 1\r\n\r\n  teams:\tAsh  Birch \r\n# results\r\n\tAsh   2-1\tBirch  \r\n\r\n"
        self.assertEqual(standings(text), [Row("Ash", 1, 1, 0, 0, 2, 1, 1, 3),
                                           Row("Birch", 1, 0, 0, 1, 1, 2, -1, 0)])

    def test_leading_zeros_and_names(self):
        rows = standings("teams: a_1 Zed9\na_1 01-003 Zed9\n")
        self.assertEqual(rows[0], Row("Zed9", 1, 1, 0, 0, 3, 1, 2, 3))

    def test_unplayed_teams_listed(self):
        self.assertEqual(standings("teams: Solo"), [Row("Solo", 0, 0, 0, 0, 0, 0, 0, 0)])

    def test_errors(self):
        bad = [
            "", "# only a comment\n", "teams:", "teams: A A", "teams: A deduct", "teams: 9A B",
            "teams: A-B C", "A 1-0 B\nteams: A B", "teams: A B\nteams: A B",
            "teams: A B\nA 1-0 Z", "teams: A B\nA 1-0 A", "teams: A B\nA 1-0 B\nA 2-2 B",
            "teams: A B\nA W/O B\nA 1-0 B", "teams: A B\nA 1-0 B p3-2", "teams: A B\nA 1-1 B p3-3",
            "teams: A B\nA 1-1 B 3-2", "teams: A B\nA 1:0 B", "teams: A B\nA -1-0 B",
            "teams: A B\nA 1-0", "teams: A B\nA 1-0 B extra", "teams: A B\ndeduct A 0",
            "teams: A B\ndeduct Z 1", "teams: A B\ndeduct A", "teams: A B\ndeduct A x",
            "teams: A B\nA W/O B p1-0", "teams: A B\nA \u0661-0 B", "teams: A B\nA 1-0 B p\u0661-0",
            "teams: A B\nA 1-1 B q3-2", "teams: A B\ndeduct A 1 2",
        ]
        for text in bad:
            with self.subTest(text=text), self.assertRaises(LeagueError):
                standings(text)

    def test_reverse_fixture_allowed(self):
        rows = standings("teams: A B\nA 1-0 B\nB 1-0 A\n")
        self.assertEqual([r.points for r in rows], [3, 3])

    def test_error_is_value_error(self):
        self.assertTrue(issubclass(LeagueError, ValueError))


class Points(unittest.TestCase):
    def test_shootout(self):
        text = "teams: A B C\nA 1-1 B p5-4\nA 0-0 C\nC 2-2 B p1-3\n"
        self.assertEqual(standings(text), [
            Row("A", 2, 0, 2, 0, 1, 1, 0, 3),
            Row("B", 2, 0, 2, 0, 3, 3, 0, 3),
            Row("C", 2, 0, 2, 0, 2, 2, 0, 2),
        ])

    def test_walkover(self):
        text = "teams: P Q R\nP W/O Q\nP 0-1 R\nQ 6-0 R\nR 0-0 Q\n"
        self.assertEqual(standings(text), [
            Row("R", 3, 1, 1, 1, 1, 6, -5, 4),
            Row("Q", 3, 1, 1, 1, 6, 3, 3, 3),
            Row("P", 2, 1, 0, 1, 3, 1, 2, 3),
        ])

    def test_walkover_negative_points(self):
        rows = standings("teams: A B\nA W/O B")
        self.assertEqual(rows[1], Row("B", 1, 0, 0, 1, 0, 3, -3, -1))

    def test_deductions_accumulate(self):
        rows = standings("teams: K L M\nK 1-0 L\ndeduct K 1\ndeduct K 2\ndeduct M 1\n")
        self.assertEqual([(r.team, r.points) for r in rows], [("K", 0), ("L", 0), ("M", -1)])


class Ranking(unittest.TestCase):
    RECURSIVE = """teams: A B C X Y
A 1-0 B
A 0-0 C
C 1-0 A
B 1-0 C
C 0-0 B
A 0-0 X
B 5-5 X
X 1-0 C
Y 2-0 X
deduct X 3
"""

    def test_mini_table_recursion(self):
        rows = standings(self.RECURSIVE)
        self.assertEqual(rows, [
            Row("C", 5, 1, 2, 2, 1, 2, -1, 5),
            Row("A", 4, 1, 2, 1, 1, 1, 0, 5),
            Row("B", 4, 1, 2, 1, 6, 6, 0, 5),
            Row("Y", 1, 1, 0, 0, 2, 0, 2, 3),
            Row("X", 4, 1, 2, 1, 6, 7, -1, 2),
        ])

    def test_mini_table_beats_overall(self):
        # B has the best overall goal difference but the worst mini-table
        self.assertEqual(order("teams: A B C D\nA 1-0 B\nB 9-0 C\nD 1-0 A\n"), ["D", "A", "B", "C"])
        # a three-way cycle on points: mini goal difference decides
        self.assertEqual(order("teams: A B C D\nA 1-0 B\nB 9-0 D\nD 1-0 A\n"), ["B", "A", "D", "C"])

    def test_mini_table_goal_difference_then_goals(self):
        # all three on 3 points in the cycle; mini goal difference separates
        self.assertEqual(order("teams: A B C\nA 3-0 B\nB 1-0 C\nC 2-1 A\n"), ["A", "C", "B"])
        # mini goal difference equal; mini goals scored separates
        self.assertEqual(order("teams: A B C\nA 3-2 B\nB 1-0 C\nC 1-0 A\n"), ["A", "B", "C"])

    def test_deductions_not_in_mini_table(self):
        text = "teams: K L N\nK 1-0 L\nL 9-0 N\nN 1-0 K\ndeduct L 3\nK 2-0 N\ndeduct K 3\n"
        # K 6-3 = 3, N 3, L 3-3 = 0; K and N split by their two matches
        rows = standings(text)
        self.assertEqual([(r.team, r.points) for r in rows], [("K", 3), ("N", 3), ("L", 0)])

    def test_level_deduction_mini(self):
        # K and L level on 0 after K's deduction; K won the direct match
        text = "teams: L K\nK 1-0 L\ndeduct K 3\n"
        self.assertEqual(order(text), ["K", "L"])

    def test_walkover_excluded_from_mini(self):
        self.assertEqual(order("teams: P Q R\nP W/O Q\nP 0-1 R\nQ 6-0 R\nR 0-0 Q\n"),
                         ["R", "Q", "P"])

    def test_shootout_points_in_mini(self):
        self.assertEqual(order("teams: A B C\nA 1-1 B p5-4\nA 0-0 C\nC 2-2 B p1-3\n"),
                         ["A", "B", "C"])

    def test_away_goals(self):
        self.assertEqual(order("teams: E F G H\nE 2-0 G\nH 0-2 F\n"), ["F", "E", "G", "H"])

    def test_wins(self):
        # Z and E: 3 points, gd 0, 1 goal, no away goals; Z has a win
        text = "teams: E Z G H I J\nZ 1-0 G\nZ 0-1 H\nE 1-1 I\nE 0-0 J\nE 0-0 G\nH 0-0 I\n"
        self.assertEqual(order(text), ["H", "Z", "E", "I", "J", "G"])

    def test_name_last(self):
        self.assertEqual(order("teams: b a B"), ["B", "a", "b"])
        self.assertEqual(order("teams: Q P\nP 1-1 Q\n"), ["Q", "P"])  # away goal
        self.assertEqual(order("teams: Q P\nQ 1-1 P\nP 1-1 Q\n"), ["P", "Q"])

    def test_gd_before_gf(self):
        self.assertEqual(order("teams: A B C D\nA 2-0 C\nB 3-3 D\nB 2-1 C\nA 0-0 D\n"),
                         ["A", "B", "D", "C"])


if __name__ == "__main__":
    unittest.main()
