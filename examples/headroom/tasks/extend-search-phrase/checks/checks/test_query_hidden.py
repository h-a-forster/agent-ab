import math
import unittest

import textidx
from textidx import (Index, complete, dump_jsonl, explain, highlight, idf, load_jsonl, search,
                     tokenize)

FIELDS = {"title": 2.0, "body": 1.0}

DOCS = [
    ("d1", {"title": "Quick brown fox", "body": "The quick brown fox jumps over the lazy dog."}),
    ("d2", {"title": "Lazy dogs", "body": "A brown dog and a quick cat."}),
    ("d3", {"title": "State of the art", "body": "The state of the art in fox research."}),
    ("d4", {"title": "Fox", "body": "go go go fox"}),
    ("d5", {"body": "brown quick fox"}),
    ("d6", {"title": "e-mail", "body": "mail the cat"}),
    ("d7", {"body": "state art"}),
    ("d8", {"body": "state funds new art"}),
    ("d9", {"title": "Big brown", "body": "fox den"}),
]
N = len(DOCS)


def build(docs=DOCS):
    idx = Index(dict(FIELDS))
    for doc_id, fields in docs:
        idx.add(doc_id, dict(fields))
    return idx


def ids(hits):
    return [h.doc_id for h in hits]


def I(df, n=N):
    return 1.0 + math.log(n / df)


class Base(unittest.TestCase):
    def setUp(self):
        self.idx = build()

    def q(self, query):
        return set(ids(self.idx.search(query)))

    def score(self, query, doc_id):
        for hit in self.idx.search(query):
            if hit.doc_id == doc_id:
                return hit.score
        self.fail(f"{doc_id} not in results of {query!r}")


# ---------------------------------------------------------------------------------------------
# Existing behaviour
# ---------------------------------------------------------------------------------------------


def small():
    idx = Index({"title": 2.0, "body": 1.0})
    idx.add("d1", {"title": "Quick brown fox", "body": "The fox jumps over the lazy dog."})
    idx.add("d2", {"body": "A lazy afternoon, a lazy cat."})
    idx.add("d3", {"title": "Fox news", "body": "Nothing lazy here."})
    return idx


class Existing(unittest.TestCase):
    def test_tokenize_positions(self):
        toks = tokenize("The fox, the DOG!")
        self.assertEqual([(t.term, t.position) for t in toks],
                         [("the", 0), ("fox", 1), ("the", 2), ("dog", 3)])
        self.assertEqual((toks[3].start, toks[3].end), (13, 16))

    def test_postings(self):
        idx = small()
        self.assertEqual(idx.postings("fox"), {"d1": {"title": [2], "body": [1]},
                                               "d3": {"title": [0]}})
        self.assertEqual(idx.doc_freq("lazy"), 3)
        self.assertNotIn("the", idx.terms())
        idx.postings("fox")["d1"]["title"].append(99)
        self.assertEqual(idx.positions("fox", "d1", "title"), [2])

    def test_search_and_rank(self):
        idx = small()
        hits = idx.search("fox lazy")
        self.assertEqual([h.doc_id for h in hits], ["d1", "d3"])
        fox, lazy = 1 + math.log(3 / 2), 1 + math.log(3 / 3)
        self.assertAlmostEqual(hits[0].score, 3 * fox + lazy)
        self.assertAlmostEqual(hits[1].score, 2 * fox + lazy)
        self.assertAlmostEqual(idf(idx, "fox"), fox)
        self.assertEqual(search(idx, "the"), [])
        self.assertEqual(search(idx, ""), [])
        self.assertEqual(search(idx, "  "), [])
        self.assertEqual(ids(idx.search("lazy", limit=2)), ["d2", "d1"])
        self.assertEqual(idx.search("lazy", limit=0), [])
        with self.assertRaises(ValueError):
            idx.search("lazy", limit=-1)
        with self.assertRaises(TypeError):
            idx.search(None)

    def test_plain_queries_unchanged(self):
        idx = build()
        # terms e, mail, quick, brown, all required: no document has all four
        self.assertEqual(idx.search("e-mail quick, Brown!"), [])
        hits = idx.search("Brown, the QUICK brown")
        self.assertEqual(ids(hits), ["d1", "d2", "d5"])
        brown, quick = I(4), I(3)
        self.assertAlmostEqual(hits[0].score, 3 * brown + 3 * quick)
        self.assertAlmostEqual(hits[1].score, brown + quick)
        self.assertAlmostEqual(hits[2].score, brown + quick)

    def test_highlight_explain_complete(self):
        idx = small()
        self.assertEqual(highlight(idx, "d1", "body", "lazy fox"),
                         "The [fox] jumps over the [lazy] dog.")
        self.assertEqual(highlight(idx, "d2", "body", "lazy", open="<", close=">"),
                         "A <lazy> afternoon, a <lazy> cat.")
        self.assertEqual([label for label, _ in explain(idx, "d1", "lazy fox")],
                         ["lazy", "fox"])
        self.assertEqual(complete(idx, "f"), ["fox"])
        self.assertEqual(complete(idx, "LA"), ["lazy"])
        with self.assertRaises(KeyError):
            highlight(idx, "nope", "body", "fox")
        with self.assertRaises(ValueError):
            highlight(idx, "d1", "nope", "fox")
        with self.assertRaises(KeyError):
            explain(idx, "nope", "fox")

    def test_jsonl_round_trip(self):
        idx = small()
        text = dump_jsonl(idx)
        again = load_jsonl(text, {"title": 2.0, "body": 1.0})
        self.assertEqual(dump_jsonl(again), text)

    def test_add_rules(self):
        idx = small()
        with self.assertRaises(ValueError):
            idx.add("d1", {"body": "again"})
        with self.assertRaises(ValueError):
            idx.add("d9", {"nope": "x"})
        self.assertEqual(idx.get("d2"), {"title": "", "body": "A lazy afternoon, a lazy cat."})


# ---------------------------------------------------------------------------------------------
# Syntax (rules 1-7)
# ---------------------------------------------------------------------------------------------


class Syntax(Base):
    def test_query_error_type(self):
        self.assertTrue(issubclass(textidx.QueryError, ValueError))

    def test_operator_words_are_case_sensitive(self):
        self.assertEqual(self.q("fox NOT dog"), {"d3", "d4", "d5", "d9"})
        self.assertEqual(self.q("fox Not dog"), set())   # "not" is an ordinary term
        self.assertEqual(self.q("cat OR mail"), {"d2", "d6"})
        # "or" / "oR" are ordinary words, and stopwords: cat AND mail
        self.assertEqual(self.q("cat or mail"), {"d6"})
        self.assertEqual(self.q("cat oR mail"), {"d6"})

    def test_field_scope(self):
        self.assertEqual(self.q("title:fox"), {"d1", "d4"})
        self.assertEqual(self.q("body:fox"), {"d1", "d3", "d4", "d5", "d9"})
        self.assertEqual(self.q("title:brown"), {"d1", "d9"})
        self.assertEqual(self.q('title:"brown fox"'), {"d1"})
        self.assertEqual(self.q('body:"brown fox"'), {"d1"})
        self.assertEqual(self.q("title:e-mail"), {"d6"})
        self.assertEqual(self.q("body:e-mail"), set())
        self.assertEqual(self.q("title:THE"), set())

    def test_unknown_field_prefix_is_a_word(self):
        self.assertEqual(self.q("state:art"), {"d3", "d7", "d8"})
        self.assertEqual(self.q("nofield:fox"), set())     # terms nofield AND fox
        self.assertEqual(self.q("go:fox"), {"d4"})

    def test_bad_field_scope(self):
        for query in ("title:", "title: fox", "fox title:", "title:(fox)"):
            with self.subTest(query=query):
                with self.assertRaises(textidx.QueryError):
                    self.idx.search(query)

    def test_word_with_several_terms(self):
        self.assertEqual(self.q("e-mail"), {"d6"})
        self.assertEqual(self.q("mail-cat"), {"d6"})
        self.assertEqual(self.q("brown-fox OR cat"), {"d1", "d2", "d5", "d6", "d9"})

    def test_precedence(self):
        # a OR b c == a OR (b AND c)
        self.assertEqual(self.q("mail OR brown cat"), {"d2", "d6"})
        self.assertEqual(self.q("mail OR brown AND cat"), {"d2", "d6"})
        self.assertEqual(self.q("(mail OR brown) cat"), {"d2", "d6"})
        self.assertEqual(self.q("(mail OR brown) AND dog"), {"d1", "d2"})
        self.assertEqual(self.q("dog mail OR brown"), {"d1", "d2", "d5", "d9"})
        # NOT binds tighter than AND and OR
        self.assertEqual(self.q("NOT fox cat"), {"d2", "d6"})
        self.assertEqual(self.q("NOT fox OR cat"), {"d2", "d6", "d7", "d8"})
        self.assertEqual(self.q("NOT (fox OR cat)"), {"d7", "d8"})
        self.assertEqual(self.q("NOT NOT cat"), {"d2", "d6"})
        self.assertEqual(self.q("cat NOT NOT mail"), {"d6"})

    def test_parentheses_nesting(self):
        self.assertEqual(self.q("((fox) AND ((go)))"), {"d4"})
        self.assertEqual(self.q("(state art) (funds OR research)"), {"d3", "d8"})

    def test_syntax_errors(self):
        bad = ["AND a", "fox OR", "NOT", "fox AND OR cat", "(NOT)", "(fox", "fox)", "()",
               "fox ()", '"quick fox', 'fox "', "the AND", "OR", "fox NOT", "((fox)"]
        for query in bad:
            with self.subTest(query=query):
                with self.assertRaises(textidx.QueryError):
                    self.idx.search(query)
                with self.assertRaises(textidx.QueryError):
                    highlight(self.idx, "d1", "body", query)
                with self.assertRaises(textidx.QueryError):
                    explain(self.idx, "d1", query)

    def test_empty_operands(self):
        self.assertEqual(self.idx.search("the"), [])
        self.assertEqual(self.idx.search("NOT the"), [])
        self.assertEqual(self.idx.search('""'), [])
        self.assertEqual(self.idx.search('"the of"'), [])
        self.assertEqual(self.idx.search("(the) (of)"), [])
        self.assertEqual(self.q("the OR cat"), {"d2", "d6"})
        self.assertEqual(self.q("(the) cat"), {"d2", "d6"})
        self.assertEqual(self.q('cat AND ""'), {"d2", "d6"})
        self.assertEqual(self.q("cat NOT (the)"), {"d2", "d6"})
        self.assertEqual(self.q("cat OR NOT the"), {"d2", "d6"})
        self.assertEqual(highlight(self.idx, "d2", "body", "the OR of"),
                         "A brown dog and a quick cat.")
        self.assertEqual(explain(self.idx, "d2", '"the"'), [])


# ---------------------------------------------------------------------------------------------
# Phrases (rule 6)
# ---------------------------------------------------------------------------------------------


class Phrases(Base):
    def test_consecutive(self):
        self.assertEqual(self.q('"quick brown fox"'), {"d1"})
        self.assertEqual(self.q('"brown quick"'), {"d5"})
        self.assertEqual(self.q('"Brown, Fox!"'), {"d1"})

    def test_not_across_fields(self):
        self.assertEqual(self.q('"brown fox"'), {"d1"})
        self.assertEqual(self.q('"big brown"'), {"d9"})
        self.assertEqual(self.q('"fox den"'), {"d9"})

    def test_inner_stopwords_hold_one_position_each(self):
        self.assertEqual(self.q('"state of the art"'), {"d3", "d8"})
        self.assertEqual(self.q('"state art"'), {"d7"})
        self.assertEqual(self.q('"state of art"'), set())
        self.assertEqual(self.q('"quick a fox"'), {"d1"})   # quick brown fox
        self.assertEqual(self.q('"jumps the the lazy"'), {"d1"})

    def test_leading_and_trailing_stopwords_dropped(self):
        self.assertEqual(self.q('"the state of"'), self.q("state"))
        self.assertEqual(self.q('"the fox"'), self.q("fox"))
        self.assertEqual(self.idx.search('"the fox"'), self.idx.search("fox"))

    def test_overlapping_occurrences(self):
        go = I(1)
        self.assertAlmostEqual(self.score('"go go"', "d4"), 2 * (2 * go))
        self.assertAlmostEqual(self.score('"go go go"', "d4"), 1 * (3 * go))
        self.assertEqual(self.q('"go go go go"'), set())

    def test_phrase_score(self):
        # "quick brown fox": d1 title (boost 2) once, body once
        quick, brown, fox = I(3), I(4), I(5)
        self.assertAlmostEqual(self.score('"quick brown fox"', "d1"),
                               (2.0 + 1.0) * (quick + brown + fox))
        # gapped phrase: the idf of the stopwords is not counted
        state, art = I(3), I(3)
        self.assertAlmostEqual(self.score('"state of the art"', "d3"), 3.0 * (state + art))
        self.assertAlmostEqual(self.score('"state of the art"', "d8"), 1.0 * (state + art))
        # a repeated term counts each time
        self.assertAlmostEqual(self.score('"go go"', "d4"), 2 * 2 * I(1))

    def test_scoped_phrase(self):
        self.assertEqual(self.q('title:"state of the art"'), {"d3"})
        self.assertAlmostEqual(self.score('title:"state of the art"', "d3"),
                               2.0 * (I(3) + I(3)))
        self.assertEqual(self.q('body:"quick brown"'), {"d1"})
        self.assertEqual(self.q('title:"quick" body:"brown fox"'), {"d1"})


# ---------------------------------------------------------------------------------------------
# Matching and scoring (rules 8-12)
# ---------------------------------------------------------------------------------------------


class Scoring(Base):
    def test_not_alone(self):
        hits = self.idx.search("NOT fox")
        self.assertEqual(ids(hits), ["d2", "d6", "d7", "d8"])
        self.assertTrue(all(h.score == 0.0 for h in hits))
        self.assertEqual(ids(self.idx.search("NOT fox", limit=2)), ["d2", "d6"])

    def test_duplicate_leaves_count_once(self):
        base = self.score("fox", "d1")
        for query in ("fox fox", "fox OR fox", '"fox" fox', '"the fox" AND fox', "(fox) (fox)"):
            with self.subTest(query=query):
                self.assertAlmostEqual(self.score(query, "d1"), base)
        fox = I(5)
        self.assertAlmostEqual(self.score("fox title:fox", "d1"), 3 * fox + 2 * fox)
        self.assertAlmostEqual(self.score("title:fox title:fox", "d1"), 2 * fox)

    def test_or_branches_all_contribute(self):
        cat, dog, quick = I(2), I(2), I(3)
        # d2: dog (body), cat (body); "dogs" in the title is a different term
        self.assertAlmostEqual(self.score("cat OR dog", "d2"), cat + dog)
        self.assertAlmostEqual(self.score("quick (cat OR mail)", "d2"), quick + cat)
        self.assertAlmostEqual(self.score("cat OR mail", "d6"), cat + (2.0 + 1.0) * I(1))

    def test_not_leaves_never_contribute(self):
        self.assertAlmostEqual(self.score("cat NOT fox", "d2"), self.score("cat", "d2"))
        self.assertAlmostEqual(self.score("cat NOT NOT dog", "d2"), self.score("cat", "d2"))
        self.assertEqual(self.q("cat NOT NOT dog"), {"d2"})
        self.assertAlmostEqual(self.score("NOT fox OR cat", "d2"), self.score("cat", "d2"))
        self.assertEqual(self.score("NOT fox OR cat", "d7"), 0.0)

    def test_ranking_with_ties(self):
        hits = self.idx.search('"state of the art" OR "state art"')
        state, art = I(3), I(3)
        self.assertEqual(ids(hits), ["d3", "d7", "d8"])
        self.assertAlmostEqual(hits[0].score, 3 * (state + art))
        self.assertAlmostEqual(hits[1].score, state + art)
        self.assertAlmostEqual(hits[2].score, state + art)

    def test_scoped_term_score(self):
        brown = I(4)
        self.assertAlmostEqual(self.score("body:brown", "d1"), 1.0 * brown)
        self.assertAlmostEqual(self.score("title:brown", "d1"), 2.0 * brown)
        self.assertEqual(ids(self.idx.search("title:brown OR body:brown")),
                         ["d1", "d9", "d2", "d5"])


# ---------------------------------------------------------------------------------------------
# highlight and explain (rules 13-14)
# ---------------------------------------------------------------------------------------------


class HighlightExplain(Base):
    def hl(self, doc_id, field, query):
        return highlight(self.idx, doc_id, field, query)

    def test_phrase_span(self):
        self.assertEqual(self.hl("d1", "body", '"quick brown fox"'),
                         "The [quick brown fox] jumps over the lazy dog.")
        self.assertEqual(self.hl("d3", "body", '"state of the art"'),
                         "The [state of the art] in fox research.")
        self.assertEqual(self.hl("d3", "title", '"the state of the art"'),
                         "[State of the art]")

    def test_merge_overlapping_not_adjacent(self):
        self.assertEqual(self.hl("d1", "body", '"quick brown" "brown fox"'),
                         "The [quick brown fox] jumps over the lazy dog.")
        self.assertEqual(self.hl("d1", "body", "quick brown fox"),
                         "The [quick] [brown] [fox] jumps over the lazy dog.")
        self.assertEqual(self.hl("d1", "body", '"quick brown" fox'),
                         "The [quick brown] [fox] jumps over the lazy dog.")
        self.assertEqual(self.hl("d1", "body", '"quick brown fox" brown'),
                         "The [quick brown fox] jumps over the lazy dog.")
        self.assertEqual(self.hl("d4", "body", '"go go"'), "[go go go] fox")

    def test_not_and_scope(self):
        self.assertEqual(self.hl("d1", "body", "fox NOT lazy"),
                         "The quick brown [fox] jumps over the lazy dog.")
        self.assertEqual(self.hl("d1", "body", "title:fox"),
                         "The quick brown fox jumps over the lazy dog.")
        self.assertEqual(self.hl("d1", "title", "title:fox body:quick"), "Quick brown [fox]")
        self.assertEqual(self.hl("d1", "title", 'body:"quick brown" title:"brown fox"'),
                         "Quick [brown fox]")

    def test_highlight_without_match(self):
        self.assertEqual(self.hl("d2", "body", "brown AND zebra"),
                         "A [brown] dog and a quick cat.")
        self.assertEqual(self.hl("d2", "body", '"dog quick" cat'),
                         "A brown dog and a quick [cat].")

    def test_explain_labels_and_order(self):
        out = explain(self.idx, "d3",
                      'research title:"state of the art" fox NOT dog "state of the art" '
                      'title:state fox')
        self.assertEqual([label for label, _ in out],
                         ["research", 'title:"state _ _ art"', "fox", '"state _ _ art"',
                          "title:state"])
        state, art = I(3), I(3)
        self.assertAlmostEqual(dict(out)['"state _ _ art"'], 3 * (state + art))
        self.assertAlmostEqual(dict(out)['title:"state _ _ art"'], 2 * (state + art))

    def test_explain_sums_to_score(self):
        for doc_id, query in (("d1", 'quick OR "brown fox" OR title:quick'),
                              ("d4", '"go go" fox'),
                              ("d3", 'state OR art NOT "fox research"')):
            with self.subTest(query=query):
                total = sum(c for _, c in explain(self.idx, doc_id, query))
                self.assertAlmostEqual(total, self.score(query, doc_id))

    def test_explain_skips_zero_and_not(self):
        out = explain(self.idx, "d2", "cat OR mail NOT dog")
        self.assertEqual([label for label, _ in out], ["cat"])
        self.assertEqual(explain(self.idx, "d2", "NOT cat"), [])
        self.assertEqual([label for label, _ in explain(self.idx, "d1", '"the fox"')], ["fox"])
        self.assertEqual([label for label, _ in explain(self.idx, "d6", "e-mail")],
                         ["e", "mail"])


# ---------------------------------------------------------------------------------------------
# remove and update (rules 15-16)
# ---------------------------------------------------------------------------------------------

QUERIES = ["fox", "NOT fox", '"quick brown fox"', "cat OR mail", "title:brown OR body:brown",
           '"state of the art"', "lazy", "go"]


class Updates(unittest.TestCase):
    def assertSameIndex(self, got, want):
        self.assertEqual(len(got), len(want))
        self.assertEqual(got.ids(), want.ids())
        self.assertEqual(got.terms(), want.terms())
        for term in want.terms():
            self.assertEqual(got.postings(term), want.postings(term), term)
            self.assertEqual(got.doc_freq(term), want.doc_freq(term), term)
        for query in QUERIES:
            g, w = got.search(query), want.search(query)
            self.assertEqual(ids(g), ids(w), query)
            for a, b in zip(g, w):
                self.assertAlmostEqual(a.score, b.score, msg=query)
        self.assertEqual(dump_jsonl(got), dump_jsonl(want))
        for prefix in ("", "s", "f", "g"):
            self.assertEqual(complete(got, prefix, limit=50), complete(want, prefix, limit=50))

    def test_remove(self):
        idx = build()
        idx.remove("d4")
        self.assertNotIn("d4", idx)
        self.assertNotIn("go", idx.terms())
        self.assertEqual(idx.postings("go"), {})
        self.assertEqual(idx.doc_freq("fox"), 4)
        with self.assertRaises(KeyError):
            idx.get("d4")
        self.assertSameIndex(idx, build([d for d in DOCS if d[0] != "d4"]))

    def test_remove_several_then_readd(self):
        idx = build()
        for doc_id in ("d1", "d7", "d9"):
            idx.remove(doc_id)
        self.assertNotIn("den", idx.terms())
        self.assertNotIn("jumps", complete(idx, "j"))
        self.assertSameIndex(idx, build([d for d in DOCS if d[0] not in ("d1", "d7", "d9")]))
        idx.add("d7", {"body": "state art"})
        self.assertSameIndex(idx, build([d for d in DOCS if d[0] not in ("d1", "d9")]))

    def test_remove_missing(self):
        idx = build()
        with self.assertRaises(KeyError):
            idx.remove("zz")
        self.assertEqual(len(idx), N)

    def test_not_after_remove(self):
        idx = build()
        idx.remove("d2")
        self.assertEqual(ids(idx.search("NOT fox")), ["d6", "d7", "d8"])

    def test_update(self):
        idx = build()
        idx.update("d4", {"body": "zebra crossing fox"})
        self.assertEqual(idx.get("d4"), {"title": "", "body": "zebra crossing fox"})
        self.assertNotIn("go", idx.terms())
        self.assertEqual(idx.positions("fox", "d4", "body"), [2])
        self.assertEqual(idx.positions("fox", "d4", "title"), [])
        self.assertEqual(ids(idx.search("zebra")), ["d4"])
        want = [d for d in DOCS if d[0] != "d4"] + [("d4", {"body": "zebra crossing fox"})]
        self.assertSameIndex(idx, build(want))

    def test_update_errors_leave_document(self):
        idx = build()
        with self.assertRaises(KeyError):
            idx.update("zz", {"body": "x"})
        self.assertNotIn("zz", idx)
        with self.assertRaises(ValueError):
            idx.update("d4", {"nope": "x"})
        with self.assertRaises(ValueError):
            idx.update("d4", {"body": 5})
        self.assertSameIndex(idx, build())


if __name__ == "__main__":
    unittest.main()
