import unittest

from loadplan import pack


class PackTest(unittest.TestCase):
    def test_example(self):
        out = pack([("a", 4), ("b", 7), ("c", 3), ("d", 12), ("e", 3)], capacity=10)
        self.assertEqual(out, {"bins": [["b", "c"], ["a", "e"]], "free": [0, 3],
                               "oversize": ["d"], "unplaced": []})

    def test_max_bins(self):
        out = pack([("a", 6), ("b", 6), ("c", 4)], capacity=10, max_bins=1)
        self.assertEqual(out["bins"], [["a", "c"]])
        self.assertEqual(out["unplaced"], ["b"])

    def test_bad_capacity(self):
        with self.assertRaises(ValueError):
            pack([], 0)


if __name__ == "__main__":
    unittest.main()
