import math
import unittest

from textidx import (Index, complete, dump_jsonl, explain, highlight, idf, load_jsonl, search,
                     tokenize)


def sample():
    idx = Index({"title": 2.0, "body": 1.0})
    idx.add("d1", {"title": "Quick brown fox", "body": "The fox jumps over the lazy dog."})
    idx.add("d2", {"body": "A lazy afternoon, a lazy cat."})
    idx.add("d3", {"title": "Fox news", "body": "Nothing lazy here."})
    return idx


class Basics(unittest.TestCase):
    def test_tokenize_positions(self):
        toks = tokenize("The fox, the DOG!")
        self.assertEqual([(t.term, t.position) for t in toks],
                         [("the", 0), ("fox", 1), ("the", 2), ("dog", 3)])
        self.assertEqual((toks[3].start, toks[3].end), (13, 16))

    def test_postings(self):
        idx = sample()
        self.assertEqual(idx.postings("fox"), {"d1": {"title": [2], "body": [1]},
                                               "d3": {"title": [0]}})
        self.assertEqual(idx.doc_freq("lazy"), 3)
        self.assertNotIn("the", idx.terms())

    def test_search_and_rank(self):
        idx = sample()
        hits = idx.search("fox lazy")
        self.assertEqual([h.doc_id for h in hits], ["d1", "d3"])
        n = 3
        fox, lazy = 1 + math.log(n / 2), 1 + math.log(n / 3)
        self.assertAlmostEqual(hits[0].score, 3 * fox + lazy)
        self.assertAlmostEqual(idf(idx, "fox"), fox)
        self.assertEqual(search(idx, "the"), [])

    def test_highlight_explain_complete(self):
        idx = sample()
        self.assertEqual(highlight(idx, "d1", "body", "lazy fox"),
                         "The [fox] jumps over the [lazy] dog.")
        self.assertEqual([label for label, _ in explain(idx, "d1", "lazy fox")],
                         ["lazy", "fox"])
        self.assertEqual(complete(idx, "f"), ["fox"])

    def test_jsonl_round_trip(self):
        idx = sample()
        text = dump_jsonl(idx)
        again = load_jsonl(text, {"title": 2.0, "body": 1.0})
        self.assertEqual(dump_jsonl(again), text)


if __name__ == "__main__":
    unittest.main()
