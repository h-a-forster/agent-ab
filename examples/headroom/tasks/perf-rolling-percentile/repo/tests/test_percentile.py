import unittest

from rollstat import rolling_percentiles


class PercentileTest(unittest.TestCase):
    def test_example(self):
        samples = [(0, 30), (1, 10), (1, None), (5, 20), (11, 50)]
        self.assertEqual(rolling_percentiles(samples, window=10, q=50), [30, 10, 10, 20, 20])

    def test_min_count(self):
        self.assertEqual(rolling_percentiles([(0, 1), (1, 2)], 5, 100, min_count=2), [None, 2])

    def test_backwards_time(self):
        with self.assertRaises(ValueError):
            rolling_percentiles([(2, 1), (1, 1)], 5, 50)


if __name__ == "__main__":
    unittest.main()
