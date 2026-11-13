import unittest

from citekit import (Bibliography, CitationError, Entry, Name, fold, format_pages, initials, intext_authors,
                     intext_name, page_count, parse_name, reference_authors, reference_name, title_key)

DASH = "\u2013"


def names(*texts):
    return [parse_name(t) for t in texts]


# 1. "Given Family, Suffix" ---------------------------------------------------------------
class SuffixCommaForm(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_name("Martin Luther King, Jr."), Name("Martin Luther", "", "King", "Jr."))
        self.assertEqual(parse_name("John Smith, III"), Name("John", "", "Smith", "III"))
        self.assertEqual(parse_name("Juan de la Cruz, Sr"), Name("Juan", "de la", "Cruz", "Sr"))
        self.assertEqual(parse_name("  Henry   Ford ,  II "), Name("Henry", "", "Ford", "II"))

    def test_double_suffix_rejected(self):
        with self.assertRaises(CitationError):
            parse_name("John Smith Jr., III")

    def test_non_suffix_second_part_still_given(self):
        self.assertEqual(parse_name("King, Martin"), Name("Martin", "", "King", ""))
        self.assertEqual(parse_name("Smith, Junior"), Name("Junior", "", "Smith", ""))
        self.assertEqual(parse_name("Smith, jr"), Name("jr", "", "Smith", ""))
        self.assertEqual(parse_name("García Márquez, Gabriel"), Name("Gabriel", "", "García Márquez", ""))
        self.assertEqual(parse_name("de la Cruz, Juan"), Name("Juan", "de la", "Cruz", ""))

    def test_reference_and_citation(self):
        bib = Bibliography([Entry(["Martin Luther King, Jr."], 1963, "Strength to love", key="k")])
        self.assertEqual(bib.reference("k"), "King, M. L., Jr. (1963). Strength to love.")
        self.assertEqual(bib.cite("k"), "(King, 1963)")
        self.assertEqual(reference_name(parse_name("John Smith, III")), "Smith, J., III")

    def test_sorting_and_identity(self):
        bib = Bibliography([
            Entry(["Lee, Ann"], 1960, "L", key="lee"),
            Entry(["Martin Luther King, Jr."], 1963, "A", key="k1"),
            Entry(["King, Jr., Martin Luther"], 1963, "B", key="k2"),
        ])
        self.assertEqual(bib.keys(), ["k1", "k2", "lee"])
        self.assertEqual(bib.year_label("k1"), "1963a")
        self.assertEqual(bib.year_label("k2"), "1963b")
        self.assertEqual(bib.cite_many(["lee", "k2", "k1"]), "(King, 1963a, 1963b; Lee, 1960)")


# 2. Folding of accents ---------------------------------------------------------------------
class Folding(unittest.TestCase):
    def test_fold(self):
        self.assertEqual(fold("Émile"), "emile")
        self.assertEqual(fold("Ångström"), "angstrom")
        self.assertEqual(fold("Weiß"), "weiss")
        self.assertEqual(fold("Øre"), "øre")
        self.assertEqual(fold("ÉCOLE"), "ecole")

    def test_title_key(self):
        self.assertEqual(title_key("The  Élan   vital"), "elan vital")
        self.assertEqual(title_key("The"), "the")
        self.assertEqual(title_key("An Ödyssey"), "odyssey")
        self.assertEqual(title_key("Theory of a thing"), "theory of a thing")

    def test_sort_order(self):
        bib = Bibliography([
            Entry(["Zola, Émile"], 1880, "Z"),
            Entry(["Écrivain, Anne"], 2020, "E"),
            Entry(["Dumas, Alexandre"], 1844, "D"),
            Entry(["Fontaine, Jean"], 1668, "F"),
        ])
        self.assertEqual(bib.keys(), ["dumas1844", "ecrivain2020", "fontaine1668", "zola1880"])

    def test_generated_keys(self):
        bib = Bibliography([
            Entry(["Écrivain, Anne"], 2020, "E"),
            Entry(["Weiß, Otto"], None, "W"),
            Entry(["Ångström, Anders"], 1853, "A"),
            Entry(["Ludwig van Beethoven"], 1801, "B"),
            Entry(["O'Brien, Flann"], 1939, "O"),
        ])
        self.assertEqual(sorted(bib.keys()), sorted(["ecrivain2020", "weissnd", "angstrom1853", "beethoven1801", "obrien1939"]))

    def test_identity_folds(self):
        bib = Bibliography([
            Entry(["Müller, Anna"], 2001, "Second", key="m1"),
            Entry(["Muller, A."], 2001, "First", key="m2"),
        ])
        self.assertEqual(bib.year_label("m2"), "2001a")
        self.assertEqual(bib.year_label("m1"), "2001b")

    def test_title_order_folds(self):
        bib = Bibliography([
            Entry(["Smith, Jane"], 2020, "Zeta", key="z"),
            Entry(["Smith, Jane"], 2020, "Étude", key="e"),
            Entry(["Smith, Jane"], 2020, "Fable", key="f"),
        ])
        self.assertEqual(bib.keys(), ["e", "f", "z"])
        self.assertEqual([bib.year_label(k) for k in ("e", "f", "z")], ["2020a", "2020b", "2020c"])


# 3. et al. thresholds ------------------------------------------------------------------------
class EtAl(unittest.TestCase):
    SEVEN = ["Ames, A.", "Bell, B.", "Cole, C.", "Dunn, D.", "Eyre, E.", "Ford, F.", "Gray, G."]

    def test_intext_two(self):
        self.assertEqual(intext_authors(names("Smith, Jane", "Jones, Karl")), "Smith & Jones")
        self.assertEqual(intext_authors(names("Vincent van Gogh", "Jones, Karl")), "van Gogh & Jones")

    def test_intext_three(self):
        self.assertEqual(intext_authors(names("Smith, Jane", "Jones, Karl", "Lee, Al")), "Smith et al.")

    def test_reference_seven(self):
        self.assertEqual(reference_authors(names(*self.SEVEN)),
                         "Ames, A., Bell, B., Cole, C., Dunn, D., Eyre, E., Ford, F., & Gray, G.")

    def test_reference_eight(self):
        self.assertEqual(reference_authors(names(*self.SEVEN, "Hale, H.")),
                         "Ames, A., Bell, B., Cole, C., Dunn, D., Eyre, E., Ford, F., et al.")

    def test_reference_two_and_one(self):
        self.assertEqual(reference_authors(names("Smith, Jane", "Jones, Karl")), "Smith, J., & Jones, K.")
        self.assertEqual(reference_authors(names("Plato")), "Plato")

    def test_through_bibliography(self):
        bib = Bibliography([
            Entry(["Smith, Jane", "Jones, Karl"], 2020, "Two", key="two"),
            Entry(self.SEVEN, 2021, "Seven", key="seven"),
        ])
        self.assertEqual(bib.cite("two"), "(Smith & Jones, 2020)")
        self.assertEqual(bib.label("two"), "Smith & Jones")
        self.assertEqual(bib.label("seven"), "Ames et al.")
        self.assertEqual(bib.reference("seven"),
                         "Ames, A., Bell, B., Cole, C., Dunn, D., Eyre, E., Ford, F., & Gray, G. (2021). Seven.")


# 4. Disambiguation needs identical author lists ------------------------------------------------
class Disambiguation(unittest.TestCase):
    def test_different_coauthors(self):
        bib = Bibliography([
            Entry(["Smith, Jane", "Jones, Karl"], 2020, "B", key="sj"),
            Entry(["Smith, Jane", "Lee, Al"], 2020, "A", key="sl"),
        ])
        self.assertEqual(bib.year_label("sj"), "2020")
        self.assertEqual(bib.year_label("sl"), "2020")
        self.assertEqual(bib.cite("sl"), "(Smith & Lee, 2020)")
        self.assertEqual(bib.reference("sj"), "Smith, J., & Jones, K. (2020). B.")

    def test_prefix_list_differs(self):
        bib = Bibliography([
            Entry(["Smith, Jane"], 2020, "B", key="s"),
            Entry(["Smith, Jane", "Jones, Karl"], 2020, "A", key="sj"),
        ])
        self.assertEqual(bib.keys(), ["s", "sj"])
        self.assertEqual(bib.year_label("s"), "2020")
        self.assertEqual(bib.year_label("sj"), "2020")

    def test_same_list_gets_letters(self):
        bib = Bibliography([
            Entry(["Smith, Jane", "Jones, Karl"], 2020, "The b", key="b"),
            Entry(["Smith, J.", "Jones, K."], 2020, "A a", key="a"),
            Entry(["Smith, Jane", "Lee, Al"], 2020, "C", key="c"),
        ])
        self.assertEqual(bib.year_label("a"), "2020a")
        self.assertEqual(bib.year_label("b"), "2020b")
        self.assertEqual(bib.year_label("c"), "2020")
        self.assertEqual(bib.cite_many(["b", "c", "a"]), "(Smith & Jones, 2020a, 2020b; Smith & Lee, 2020)")

    def test_et_al_lists_sharing_first_author(self):
        bib = Bibliography([
            Entry(["Smith, Jane", "Jones, Karl", "Lee, Al"], 2019, "X", key="x"),
            Entry(["Smith, Jane", "Lee, Al", "Jones, Karl"], 2019, "Y", key="y"),
        ])
        self.assertEqual(bib.cite("x"), "(Smith et al., 2019)")
        self.assertEqual(bib.cite("y"), "(Smith et al., 2019)")

    def test_no_date(self):
        bib = Bibliography([
            Entry(["Doe, Jo"], None, "Second", key="d2"),
            Entry(["Doe, Jo"], None, "First", key="d1"),
            Entry(["Doe, Jo", "Roe, Ri"], None, "Other", key="d3"),
            Entry(["Doe, Jo"], 1999, "Dated", key="d4"),
        ])
        self.assertEqual(bib.year_label("d1"), "n.d.-a")
        self.assertEqual(bib.year_label("d2"), "n.d.-b")
        self.assertEqual(bib.year_label("d3"), "n.d.")
        self.assertEqual(bib.year_label("d4"), "1999")
        self.assertEqual(bib.keys(), ["d1", "d2", "d4", "d3"])
        self.assertEqual(bib.cite("d2"), "(Doe, n.d.-b)")


# 5. Abbreviated page ranges that cross a power of ten -----------------------------------------
class PageCarry(unittest.TestCase):
    def test_full(self):
        self.assertEqual(format_pages("1999-03"), "1999" + DASH + "2003")
        self.assertEqual(format_pages("195-4"), "195" + DASH + "204")
        self.assertEqual(format_pages("98-9"), "98" + DASH + "99")
        self.assertEqual(format_pages("99-2"), "99" + DASH + "102")
        self.assertEqual(format_pages("1999 \u2013 3"), "1999" + DASH + "2003")

    def test_no_carry_needed_unchanged(self):
        self.assertEqual(format_pages("1499-501"), "1499" + DASH + "1501")
        self.assertEqual(format_pages("321--28"), "321" + DASH + "328")
        self.assertEqual(format_pages("321-21"), "321")

    def test_compact(self):
        self.assertEqual(format_pages("1999-03", "compact"), "1999" + DASH + "2003")
        self.assertEqual(format_pages("1295-03", "compact"), "1295" + DASH + "303")
        self.assertEqual(format_pages("195-4", "compact"), "195" + DASH + "204")

    def test_count(self):
        self.assertEqual(page_count("1999-03"), 5)
        self.assertEqual(page_count("195-4"), 10)
        self.assertEqual(page_count("1499-501"), 3)

    def test_through_reference_and_cite(self):
        bib = Bibliography([Entry(["Doe, Jo"], 2000, "T", "J", "4", "1999-03", key="d")])
        self.assertEqual(bib.reference("d"), "Doe, J. (2000). T. J, 4, 1999" + DASH + "2003.")
        self.assertEqual(bib.cite("d", "99-2"), "(Doe, 2000, pp. 99" + DASH + "102)")


# Regression: documented behaviour that must not change ------------------------------------------
class NameRegression(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(parse_name("Sammy Davis Jr"), Name("Sammy", "", "Davis", "Jr"))
        self.assertEqual(parse_name("Davis Jr"), Name("Davis", "", "Jr", ""))
        self.assertEqual(parse_name("Jean de la Fontaine"), Name("Jean", "de la", "Fontaine", ""))
        self.assertEqual(parse_name("bell hooks"), Name("bell", "", "hooks", ""))
        self.assertEqual(parse_name("Plato"), Name("", "", "Plato", ""))

    def test_comma_forms(self):
        self.assertEqual(parse_name("van der Berg, Anna Maria"), Name("Anna Maria", "van der", "Berg", ""))
        self.assertEqual(parse_name("King, Jr., Martin Luther"), Name("Martin Luther", "", "King", "Jr."))
        self.assertEqual(parse_name("von Braun, Sr., Wernher"), Name("Wernher", "von", "Braun", "Sr."))
        self.assertEqual(parse_name("van, Ann"), Name("Ann", "", "van", ""))

    def test_errors(self):
        for bad in ("", " , x", "Smith,", "a, b, c, d", None):
            with self.assertRaises(CitationError):
                parse_name(bad)

    def test_formatting(self):
        self.assertEqual(initials("Martin Luther"), "M. L.")
        self.assertEqual(initials("jean-paul"), "J.-P.")
        self.assertEqual(initials(""), "")
        self.assertEqual(reference_name(parse_name("Plato")), "Plato")
        self.assertEqual(reference_name(parse_name("van Gogh, Vincent")), "van Gogh, V.")
        self.assertEqual(intext_name(parse_name("Ludwig van Beethoven")), "van Beethoven")


class PageRegression(unittest.TestCase):
    def test_compact_rules(self):
        cases = {"321-28": "321" + DASH + "28", "1496-1504": "1496" + DASH + "504",
                 "1536-38": "1536" + DASH + "38", "71-78": "71" + DASH + "78",
                 "100-104": "100" + DASH + "104", "998-1002": "998" + DASH + "1002",
                 "1100-1113": "1100" + DASH + "1113", "1103-1104": "1103" + DASH + "04"}
        for text, expected in cases.items():
            self.assertEqual(format_pages(text, "compact"), expected, text)

    def test_non_numeric_and_single(self):
        self.assertEqual(format_pages("e101-e110"), "e101" + DASH + "e110")
        self.assertEqual(format_pages(" xii "), "xii")
        self.assertEqual(format_pages("12"), "12")
        self.assertIsNone(page_count("e101-e110"))
        self.assertEqual(page_count("7"), 1)

    def test_errors(self):
        for bad in ("", "5-", "1-2-3", "50-40"):
            with self.assertRaises(CitationError):
                format_pages(bad)
        with self.assertRaises(CitationError):
            format_pages("1-2", "short")


class BibliographyRegression(unittest.TestCase):
    def test_example(self):
        bib = Bibliography([
            Entry(["Vincent van Gogh"], 1888, "Letters to Theo", "Arles Press", "2", "321-28"),
            Entry(["Smith, Jane", "Jones, Karl"], 2020, "On things"),
        ])
        self.assertEqual(bib.format(), [
            "van Gogh, V. (1888). Letters to Theo. Arles Press, 2, 321" + DASH + "328.",
            "Smith, J., & Jones, K. (2020). On things.",
        ])
        self.assertEqual(bib.keys(), ["gogh1888", "smith2020"])

    def test_sort_particle_and_given(self):
        bib = Bibliography([
            Entry(["van Gogh, Vincent"], 1888, "x", key="vg"),
            Entry(["Gogh, Anna"], 1900, "x", key="ga"),
            Entry(["Gogh, Vincent"], 1700, "x", key="gv"),
            Entry(["Adams, Ann"], 2001, "x", key="aa"),
        ])
        self.assertEqual(bib.keys(), ["aa", "ga", "gv", "vg"])

    def test_year_and_title_order(self):
        bib = Bibliography([
            Entry(["Doe, Jo"], 2001, "x", key="b"),
            Entry(["Doe, Jo"], None, "x", key="a"),
            Entry(["Doe, Jo"], 1999, "x", key="c"),
        ])
        self.assertEqual(bib.keys(), ["a", "c", "b"])

    def test_generated_key_collisions(self):
        bib = Bibliography([
            Entry(["Doe, Jo"], 2001, "A", key="doe2001-2"),
            Entry(["Doe, Jo"], 2001, "B"),
            Entry(["Doe, Al"], 2001, "C"),
            Entry(["Doe, Bo"], 2001, "D"),
        ])
        self.assertEqual(sorted(bib.keys()), ["doe2001", "doe2001-2", "doe2001-3", "doe2001-4"])
        self.assertEqual(bib.entry("doe2001-3").title, "C")
        with self.assertRaises(CitationError):
            Bibliography([Entry(["A, B"], 1, "x", key="k"), Entry(["C, D"], 2, "y", key="k")])
        with self.assertRaises(CitationError):
            Bibliography([Entry([], 1, "x")])

    def test_reference_punctuation(self):
        bib = Bibliography([
            Entry(["Doe, Jo"], 2001, "Why?", key="q"),
            Entry(["Doe, Jo"], 2002, "Done.", "Mag", key="d"),
            Entry(["Doe, Jo"], 2003, "Plain", "Mag", pages="7", key="p"),
        ])
        self.assertEqual(bib.reference("q"), "Doe, J. (2001). Why?")
        self.assertEqual(bib.reference("d"), "Doe, J. (2002). Done. Mag.")
        self.assertEqual(bib.reference("p"), "Doe, J. (2003). Plain. Mag, 7.")

    def test_cite_variants(self):
        bib = Bibliography([
            Entry(["Doe, Jo"], 2001, "A", key="a"),
            Entry(["Zed, Al"], 1999, "Z", key="z"),
            Entry(["Doe, Jo"], 2003, "B", key="b"),
        ])
        self.assertEqual(bib.cite("a", " 12 "), "(Doe, 2001, p. 12)")
        self.assertEqual(bib.cite("a", "xii"), "(Doe, 2001, p. xii)")
        self.assertEqual(bib.cite("a", "5-9"), "(Doe, 2001, pp. 5" + DASH + "9)")
        self.assertEqual(bib.cite_many(["z", "b", "a", "z"]), "(Doe, 2001, 2003; Zed, 1999)")
        with self.assertRaises(CitationError):
            bib.cite("nope")
        with self.assertRaises(CitationError):
            bib.cite_many([])
        with self.assertRaises(CitationError):
            bib.cite_many(["a", "nope"])
