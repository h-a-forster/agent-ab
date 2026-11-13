import unittest

from geoping import match_pings


class MatchTest(unittest.TestCase):
    def test_example(self):
        pings = [("p1", "dev-a", 100, 0, 0), ("p2", "dev-b", 104, 3, 4)]
        self.assertEqual(match_pings(pings, 5, 10), [("p1", None, None), ("p2", "p1", 25)])

    def test_same_device_never_matches(self):
        pings = [("p1", "a", 0, 0, 0), ("p2", "a", 1, 0, 0)]
        self.assertEqual(match_pings(pings, 5, 10), [("p1", None, None), ("p2", None, None)])

    def test_out_of_order(self):
        with self.assertRaises(ValueError):
            match_pings([("p1", "a", 5, 0, 0), ("p2", "b", 4, 0, 0)], 1, 1)


if __name__ == "__main__":
    unittest.main()
