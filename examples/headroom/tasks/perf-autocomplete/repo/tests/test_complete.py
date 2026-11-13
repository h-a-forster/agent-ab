import unittest

from typeahead import complete


class CompleteTest(unittest.TestCase):
    def test_example(self):
        entries = [("New York", 50), ("new  york", 20), ("Newark", 30), ("York Minster", 40)]
        self.assertEqual(complete(entries, ["new", "yo", "york m"], k=2),
                         [["New York", "Newark"], ["York Minster", "New York"], ["York Minster"]])

    def test_empty_query_ranks_everything(self):
        self.assertEqual(complete([("b", 1), ("a", 1), ("c", 3)], [""]), [["c", "a", "b"]])

    def test_k_zero(self):
        self.assertEqual(complete([("a", 1)], ["a"], k=0), [[]])


if __name__ == "__main__":
    unittest.main()
