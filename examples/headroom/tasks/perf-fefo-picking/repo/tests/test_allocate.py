import unittest

from pickplan import allocate


class AllocateTest(unittest.TestCase):
    def test_example(self):
        lots = [("L1", "milk", 5, 10), ("L2", "milk", 3, 8), ("L3", "milk", 4, 8)]
        events = [
            ("order", "o1", 1, "milk", 4, "partial"),
            ("receive", "L4", 2, "milk", 2, 7),
            ("order", "o2", 7, "milk", 9, "all"),
            ("order", "o3", 7, "milk", 9, "partial"),
        ]
        picks, stock = allocate(lots, events)
        self.assertEqual(picks, [("o1", [("L2", 3), ("L3", 1)], 0), ("o2", [], 9),
                                 ("o3", [("L3", 3), ("L1", 5)], 1)])
        self.assertEqual(stock, [("L1", 0), ("L2", 0), ("L3", 0), ("L4", 2)])

    def test_days_must_not_decrease(self):
        with self.assertRaises(ValueError):
            allocate([], [("order", "a", 2, "x", 1, "all"), ("order", "b", 1, "x", 1, "all")])


if __name__ == "__main__":
    unittest.main()
