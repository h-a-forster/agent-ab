import unittest

from filesort import sort_names


class Basic(unittest.TestCase):
    def test_example(self):
        self.assertEqual(sort_names(["b.txt", "a10.txt", "a9.txt", "docs/", "A9.txt"]),
                         ["docs/", "A9.txt", "a9.txt", "a10.txt", "b.txt"])


if __name__ == "__main__":
    unittest.main()
