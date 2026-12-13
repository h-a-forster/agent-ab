import unittest

from minisearch import search, tokenize

DOCS = [("d1", "The quick brown fox; the quick dog."),
        ("d2", "Quick-thinking foxes and a fox"),
        ("d3", "lazy dog, quick quick quick")]


class SearchTest(unittest.TestCase):
    def test_example(self):
        self.assertEqual(search(DOCS, ["quick", "fox*", '"quick brown"', "quick -dog"]),
                         [["d3", "d1", "d2"], ["d2", "d1"], ["d1"], ["d2"]])

    def test_only_exclusions(self):
        self.assertEqual(search(DOCS, ["-quick"]), [[]])

    def test_tokenize(self):
        self.assertEqual(tokenize("The e-mail of A.B. is x_y"), ["mail"])


if __name__ == "__main__":
    unittest.main()
