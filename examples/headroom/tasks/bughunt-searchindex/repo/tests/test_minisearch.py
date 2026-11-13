import unittest

from minisearch import STOP_WORDS, Index, normalize, tokenize


def sample():
    idx = Index()
    idx.add("a1", "New York is a big city")
    idx.add("a2", "The big apple: New York, New York")
    idx.add("a3", "York minster is in York")
    idx.add("a4", "An apple a day")
    return idx


class AnalysisTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize("Café"), "cafe")
        self.assertEqual(normalize("STRASSE"), "strasse")

    def test_tokenize_without_stop_words(self):
        self.assertEqual(tokenize("Big apple, big_city!"), [("big", 0), ("apple", 1), ("big", 2), ("city", 3)])
        self.assertIn("the", STOP_WORDS)


class IndexTests(unittest.TestCase):
    def test_stats(self):
        idx = sample()
        self.assertEqual(len(idx), 4)
        self.assertEqual(idx.doc_length("a1"), 4)
        self.assertEqual(idx.doc_freq("York"), 3)
        self.assertEqual(idx.avg_doc_length, 3.75)

    def test_duplicates_and_missing(self):
        idx = sample()
        with self.assertRaises(ValueError):
            idx.add("a1", "again")
        with self.assertRaises(KeyError):
            idx.remove("zz")
        with self.assertRaises(KeyError):
            idx.update("zz", "text")

    def test_remove_and_update_membership(self):
        idx = sample()
        idx.remove("a4")
        self.assertNotIn("a4", idx)
        self.assertEqual(idx.search_ids("apple"), ["a2"])
        idx.update("a3", "Durham cathedral")
        self.assertEqual(idx.search_ids("cathedral"), ["a3"])
        self.assertEqual(idx.search_ids("minster"), [])


class SearchTests(unittest.TestCase):
    def test_term_ranking(self):
        idx = sample()
        self.assertEqual(idx.search_ids("york"), ["a3", "a2", "a1"])
        self.assertEqual(idx.count("york"), 3)
        self.assertEqual(idx.search_ids("york", limit=1), ["a3"])

    def test_and_semantics_and_exclusion(self):
        idx = sample()
        self.assertEqual(idx.search_ids("big york"), ["a1", "a2"])
        self.assertEqual(idx.search_ids("york -minster"), ["a2", "a1"])
        self.assertEqual(idx.search_ids("-york"), [])

    def test_phrase(self):
        idx = sample()
        self.assertEqual(sorted(idx.search_ids('"new york"')), ["a1", "a2"])
        self.assertEqual(idx.search_ids('"york new"'), ["a2"])
        self.assertEqual(idx.search_ids('"city new"'), [])

    def test_prefix(self):
        idx = sample()
        self.assertEqual(sorted(idx.search_ids("app*")), ["a2", "a4"])
        self.assertEqual(idx.terms_with_prefix("ci"), ["city"])
        self.assertEqual(idx.suggest("", limit=2), ["york", "apple"])

    def test_stop_words_only(self):
        self.assertEqual(sample().search("the and of"), [])

    def test_ties(self):
        idx = Index()
        idx.add("x1", "red fox")
        idx.add("x2", "red fox")
        self.assertEqual(idx.search_ids("fox"), ["x1", "x2"])


if __name__ == "__main__":
    unittest.main()
