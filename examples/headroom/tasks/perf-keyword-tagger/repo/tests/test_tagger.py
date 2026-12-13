import unittest

from kwtag import tag


class TagTest(unittest.TestCase):
    def test_example(self):
        text = "Flights to New  York and newark"
        kws = [("new york", "CITY"), ("Newark", "CITY"), ("new", "ADJ")]
        self.assertEqual(tag(text, kws), [(11, 20, "CITY"), (25, 31, "CITY")])

    def test_whole_words_only(self):
        self.assertEqual(tag("renew news new", [("new", 1)]), [(11, 14, 1)])

    def test_empty_phrase_ignored(self):
        self.assertEqual(tag("a b", [("  ", 1), ("b", 2)]), [(2, 3, 2)])


if __name__ == "__main__":
    unittest.main()
