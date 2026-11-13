import unittest

from league import Row, standings


class Basic(unittest.TestCase):
    def test_two_teams(self):
        rows = standings("teams: Ash Birch\nAsh 2-1 Birch\n")
        self.assertEqual(rows[0], Row("Ash", 1, 1, 0, 0, 2, 1, 1, 3))
        self.assertEqual(rows[1].team, "Birch")


if __name__ == "__main__":
    unittest.main()
