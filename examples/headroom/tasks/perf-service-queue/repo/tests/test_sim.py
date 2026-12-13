import unittest

from counterq import simulate


class SimTest(unittest.TestCase):
    def test_example(self):
        customers = [("c1", 0, 5, 0, None), ("c2", 1, 3, 0, 2), ("c3", 2, 4, 1, None)]
        self.assertEqual(simulate(customers, 1), [("c1", 0, 0), ("c2", None, 3), ("c3", 0, 5)])

    def test_two_tellers(self):
        customers = [("a", 0, 2, 0, None), ("b", 0, 2, 0, None), ("c", 0, 1, 0, None)]
        self.assertEqual(simulate(customers, 2), [("a", 0, 0), ("b", 1, 0), ("c", 0, 2)])

    def test_bad_tellers(self):
        with self.assertRaises(ValueError):
            simulate([], 0)


if __name__ == "__main__":
    unittest.main()
