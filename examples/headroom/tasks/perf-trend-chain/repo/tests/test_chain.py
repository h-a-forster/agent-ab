import unittest

from trendline import longest_chain


class ChainTest(unittest.TestCase):
    def test_examples(self):
        values = [5, 1, 3, 2, 4, None, 6, 5]
        self.assertEqual(longest_chain(values), [1, 3, 4, 6])
        self.assertEqual(longest_chain(values, max_step=1), [2, 4, 7])
        self.assertEqual(longest_chain(values, min_gap=2), [2, 4, 6])

    def test_empty(self):
        self.assertEqual(longest_chain([]), [])
        self.assertEqual(longest_chain([None, None]), [])

    def test_bad_reading(self):
        with self.assertRaises(ValueError):
            longest_chain([1, 2.5])


if __name__ == "__main__":
    unittest.main()
