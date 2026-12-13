import math
import unittest

from minisearch import Index, normalize, tokenize


def bm25(tf, df, n, length, avg, k1=1.2, b=0.75):
    idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
    return idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / avg))


DOCS = [
    ("d1", "The Tower of London"),
    ("d2", "London bridge is falling down"),
    ("d3", "Tower London Hotel"),
    ("d4", "A tower in London, the tower of the crown"),
]


def build(docs=DOCS, **kw):
    idx = Index(**kw)
    for doc_id, text in docs:
        idx.add(doc_id, text)
    return idx


def assert_same_results(test, a, b, queries):
    for q in queries:
        ra, rb = a.search(q), b.search(q)
        test.assertEqual([d for d, _ in ra], [d for d, _ in rb], q)
        for (_, sa), (_, sb) in zip(ra, rb):
            test.assertAlmostEqual(sa, sb, places=9, msg=q)


class StopWordPositions(unittest.TestCase):
    def test_tokenize_keeps_gaps(self):
        self.assertEqual(tokenize("The Tower of London"), [("tower", 1), ("london", 3)])
        self.assertEqual(tokenize("to be or not to be"), [("not", 3)])
        self.assertEqual(tokenize("Tower London"), [("tower", 0), ("london", 1)])

    def test_positions(self):
        idx = build()
        self.assertEqual(idx.positions("london", "d1"), [3])
        self.assertEqual(idx.positions("Tower", "d4"), [1, 5])
        self.assertEqual(idx.positions("crown", "d4"), [8])
        self.assertEqual(idx.positions("london", "d2"), [0])
        self.assertEqual(idx.positions("bridge", "d1"), [])

    def test_phrase_needs_exact_gap(self):
        idx = build()
        self.assertEqual(idx.search_ids('"tower london"'), ["d3"])
        self.assertEqual(sorted(idx.search_ids('"tower of london"')), ["d1", "d4"])
        self.assertEqual(sorted(idx.search_ids('"tower in london"')), ["d1", "d4"])
        self.assertEqual(idx.search_ids('"tower of the crown"'), ["d4"])
        self.assertEqual(idx.search_ids('"tower crown"'), [])

    def test_phrase_exclusion_and_count(self):
        idx = build()
        self.assertEqual(sorted(idx.search_ids('london -"tower london"')), ["d1", "d2", "d4"])
        self.assertEqual(idx.count('"tower of london"'), 2)

    def test_hyphenated_word_is_phrase(self):
        idx = Index()
        idx.add("m1", "send an e-mail today")
        idx.add("m2", "e and mail")
        idx.add("m3", "mail e")
        self.assertEqual(idx.search_ids("e-mail"), ["m1"])
        self.assertEqual(idx.search_ids('"e and mail"'), ["m2"])
        self.assertEqual(idx.positions("mail", "m1"), [3])

    def test_doc_length_excludes_stop_words(self):
        idx = build()
        self.assertEqual(idx.doc_length("d4"), 4)
        self.assertEqual(idx.doc_length("d1"), 2)


class PrefixAfterChanges(unittest.TestCase):
    def test_prefix_sees_later_documents(self):
        idx = Index()
        idx.add("p1", "apple pie")
        self.assertEqual(idx.search_ids("app*"), ["p1"])
        idx.add("p2", "application form")
        self.assertEqual(sorted(idx.search_ids("app*")), ["p1", "p2"])
        self.assertEqual(idx.terms_with_prefix("app"), ["apple", "application"])
        idx.add("p3", "apricot")
        self.assertEqual(idx.terms_with_prefix("ap"), ["apple", "application", "apricot"])

    def test_suggest_after_add(self):
        idx = Index()
        idx.add("p1", "zebra zone")
        self.assertEqual(idx.suggest("z"), ["zebra", "zone"])
        idx.add("p2", "zone zero")
        idx.add("p3", "zoo zone")
        self.assertEqual(idx.suggest("z"), ["zone", "zebra", "zero", "zoo"])
        self.assertEqual(idx.suggest("z", limit=2), ["zone", "zebra"])

    def test_prefix_after_update_and_remove(self):
        idx = Index()
        idx.add("p1", "kettle")
        idx.add("p2", "keyboard")
        self.assertEqual(idx.terms_with_prefix("ke"), ["kettle", "keyboard"])
        idx.update("p1", "kestrel")
        self.assertEqual(idx.terms_with_prefix("ke"), ["kestrel", "keyboard"])
        self.assertEqual(idx.search_ids("kes*"), ["p1"])
        idx.remove("p2")
        self.assertEqual(idx.terms_with_prefix("ke"), ["kestrel"])
        self.assertEqual(idx.suggest("k"), ["kestrel"])
        idx.add("p2", "keyboard kettle")
        self.assertEqual(idx.terms_with_prefix("ke"), ["kestrel", "kettle", "keyboard"])

    def test_prefix_scores_follow_fresh_index(self):
        idx = Index()
        idx.add("p1", "apple pie")
        idx.search("app*")
        idx.add("p2", "application apple")
        assert_same_results(self, idx, build([("p1", "apple pie"), ("p2", "application apple")]),
                            ["app*", "appl*", "pie app*"])


class RemovalStatistics(unittest.TestCase):
    def test_avg_length_after_remove(self):
        idx = build()
        self.assertEqual(idx.avg_doc_length, (2 + 4 + 3 + 4) / 4)
        idx.remove("d4")
        self.assertEqual(idx.avg_doc_length, 3.0)
        idx.remove("d1")
        self.assertEqual(idx.avg_doc_length, 3.5)
        idx.remove("d2")
        idx.remove("d3")
        self.assertEqual(idx.avg_doc_length, 0.0)
        idx.add("n", "one two")
        self.assertEqual(idx.avg_doc_length, 2.0)

    def test_scores_after_remove_match_fresh_index(self):
        idx = build()
        idx.remove("d2")
        fresh = build([d for d in DOCS if d[0] != "d2"])
        assert_same_results(self, idx, fresh, ["london", "tower", "tower london", "crown", "tow*"])
        # explicit BM25: N=3, lengths 2, 3, 4, avg 3
        score = dict(idx.search("london"))
        self.assertAlmostEqual(score["d1"], bm25(1, 3, 3, 2, 3.0), places=12)
        self.assertAlmostEqual(score["d4"], bm25(1, 3, 3, 4, 3.0), places=12)

    def test_update_matches_fresh_index(self):
        idx = build()
        idx.update("d4", "crown jewels")
        idx.update("d2", "London bridge is falling down, falling down, falling down")
        fresh = build([("d1", DOCS[0][1]), ("d2", "London bridge is falling down, falling down, falling down"),
                       ("d3", DOCS[2][1]), ("d4", "crown jewels")])
        self.assertEqual(idx.avg_doc_length, fresh.avg_doc_length)
        self.assertEqual(idx.doc_length("d2"), 8)
        assert_same_results(self, idx, fresh, ["london", "falling", "crown", "tower -hotel"])


class TieBreaking(unittest.TestCase):
    def test_ties_by_doc_id(self):
        idx = Index()
        idx.add("b", "red fox")
        idx.add("a", "red fox")
        idx.add("c", "red fox")
        self.assertEqual(idx.search_ids("fox"), ["a", "b", "c"])
        self.assertEqual(idx.search_ids("fox", limit=1), ["a"])
        self.assertEqual([d for d, _ in idx.search("red fox", limit=2)], ["a", "b"])

    def test_ties_mixed_with_scores(self):
        idx = Index()
        idx.add("z2", "cat")
        idx.add("z1", "cat dog bird")
        idx.add("y9", "cat dog bird")
        idx.add("a0", "dog")
        self.assertEqual(idx.search_ids("cat"), ["z2", "y9", "z1"])
        self.assertEqual(idx.search_ids("dog"), ["a0", "y9", "z1"])

    def test_string_order_of_ids(self):
        idx = Index()
        for doc_id in ("doc10", "doc9", "Doc1", "doc1"):
            idx.add(doc_id, "same words here")
        self.assertEqual(idx.search_ids("words"), ["Doc1", "doc1", "doc10", "doc9"])

    def test_ties_after_update(self):
        idx = Index()
        idx.add("a", "blue whale")
        idx.add("b", "blue whale")
        idx.update("a", "blue whale")
        self.assertEqual(idx.search_ids("whale"), ["a", "b"])


class PrefixNormalization(unittest.TestCase):
    def setUp(self):
        self.idx = Index()
        self.idx.add("c1", "Café society")
        self.idx.add("c2", "cafeteria menu")
        self.idx.add("c3", "Straße names")
        self.idx.add("c4", "Über alles")

    def test_search_prefix_folds_accents_and_case(self):
        self.assertEqual(sorted(self.idx.search_ids("Café*")), ["c1", "c2"])
        self.assertEqual(sorted(self.idx.search_ids("CAFÉ*")), ["c1", "c2"])
        self.assertEqual(self.idx.search_ids("Straß*"), ["c3"])
        self.assertEqual(self.idx.search_ids("über*"), ["c4"])

    def test_terms_with_prefix_normalizes(self):
        self.assertEqual(self.idx.terms_with_prefix("Café"), ["cafe", "cafeteria"])
        self.assertEqual(self.idx.terms_with_prefix("STRAß"), ["strasse"])
        self.assertEqual(self.idx.terms_with_prefix("Üb"), ["uber"])

    def test_suggest_normalizes(self):
        self.assertEqual(self.idx.suggest("CAFÉ"), ["cafe", "cafeteria"])
        self.assertEqual(self.idx.suggest("Ü"), ["uber"])

    def test_plain_terms_unchanged(self):
        self.assertEqual(self.idx.search_ids("CAFÉ"), ["c1"])
        self.assertEqual(self.idx.search_ids("strasse"), ["c3"])
        self.assertEqual(self.idx.doc_freq("Café"), 1)


class Regression(unittest.TestCase):
    def test_bm25_values(self):
        idx = build()
        res = dict(idx.search("london"))
        avg = 13 / 4
        self.assertAlmostEqual(res["d1"], bm25(1, 4, 4, 2, avg), places=12)
        self.assertAlmostEqual(res["d2"], bm25(1, 4, 4, 4, avg), places=12)
        res = dict(idx.search("tower"))
        self.assertAlmostEqual(res["d4"], bm25(2, 3, 4, 4, avg), places=12)
        res = dict(idx.search("tower london tower"))
        self.assertAlmostEqual(res["d3"], bm25(1, 3, 4, 3, avg) + bm25(1, 4, 4, 3, avg), places=12)

    def test_custom_parameters(self):
        idx = build(k1=2.0, b=0.0)
        res = dict(idx.search("tower"))
        self.assertAlmostEqual(res["d4"], bm25(2, 3, 4, 4, 13 / 4, k1=2.0, b=0.0), places=12)

    def test_prefix_scoring_sums_expansions(self):
        idx = Index()
        idx.add("x", "car cart")
        idx.add("y", "car")
        idx.add("z", "bus")
        res = dict(idx.search("car*"))
        avg = 4 / 3
        self.assertAlmostEqual(res["x"], bm25(1, 2, 3, 2, avg) + bm25(1, 1, 3, 2, avg), places=12)
        self.assertAlmostEqual(res["y"], bm25(1, 2, 3, 1, avg), places=12)
        self.assertEqual(idx.search("*"), [])
        self.assertEqual(idx.search("zz*"), [])

    def test_query_edge_cases(self):
        idx = build()
        self.assertEqual(idx.search(""), [])
        self.assertEqual(idx.search("the of"), [])
        self.assertEqual(idx.search("-tower"), [])
        self.assertEqual(idx.search_ids("london -the"), idx.search_ids("london"))
        self.assertEqual(idx.search_ids('"tower of'), idx.search_ids('"tower of"'))
        self.assertEqual(sorted(idx.search_ids('the "tower of london')), ["d1", "d4"])
        self.assertEqual(idx.search_ids("tower -hotel -crown"), ["d1"])
        self.assertEqual(idx.search_ids("missing"), [])
        self.assertEqual(idx.count("london"), 4)
        self.assertEqual(len(idx.search("london", limit=2)), 2)
        self.assertEqual(idx.search("london", limit=0), [])

    def test_statistics_and_errors(self):
        idx = build()
        self.assertEqual(idx.doc_freq("TOWER"), 3)
        self.assertEqual(idx.doc_freq("nothing"), 0)
        self.assertEqual(len(idx), 4)
        self.assertIn("d1", idx)
        with self.assertRaises(ValueError):
            idx.add("d1", "x")
        with self.assertRaises(KeyError):
            idx.remove("nope")
        with self.assertRaises(KeyError):
            idx.update("nope", "x")
        self.assertEqual(Index().avg_doc_length, 0.0)
        self.assertEqual(normalize("ÉCOLE"), "ecole")

    def test_removed_terms_leave_vocabulary(self):
        idx = build()
        idx.remove("d2")
        self.assertEqual(idx.terms_with_prefix("b"), [])
        self.assertEqual(idx.search_ids("bridge"), [])
        self.assertEqual(idx.doc_freq("london"), 3)


if __name__ == "__main__":
    unittest.main()
