import unittest

from terrain import label_regions


class RegionsTest(unittest.TestCase):
    def test_example(self):
        labels, regions = label_regions(["aA.b", "B.Ab", ".B.."])
        self.assertEqual(labels, [[1, 1, 0, 2], [3, 0, 1, 2], [0, 3, 0, 0]])
        self.assertEqual(regions, [("a", 3, (0, 0)), ("b", 2, (0, 3)), ("B", 2, (1, 0))])

    def test_min_size(self):
        labels, regions = label_regions(["x.yy"], min_size=2)
        self.assertEqual(labels, [[0, 0, 1, 1]])
        self.assertEqual(regions, [("y", 2, (0, 2))])

    def test_ragged(self):
        labels, _ = label_regions(["a", "aa", ""])
        self.assertEqual(labels, [[1], [1, 1], []])


if __name__ == "__main__":
    unittest.main()
