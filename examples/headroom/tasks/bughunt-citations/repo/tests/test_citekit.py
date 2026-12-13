import unittest

from citekit import (Bibliography, CitationError, Entry, Name, format_pages, initials, intext_authors,
                     page_count, parse_name, reference_authors, reference_name)


class NameTests(unittest.TestCase):
    def test_plain_forms(self):
        self.assertEqual(parse_name("Ludwig van Beethoven"), Name("Ludwig", "van", "Beethoven", ""))
        self.assertEqual(parse_name("Jean de la Fontaine"), Name("Jean", "de la", "Fontaine", ""))
        self.assertEqual(parse_name("Plato"), Name("", "", "Plato", ""))

    def test_comma_forms(self):
        self.assertEqual(parse_name("van Gogh, Vincent"), Name("Vincent", "van", "Gogh", ""))
        self.assertEqual(parse_name("King, Jr., Martin Luther"), Name("Martin Luther", "", "King", "Jr."))

    def test_bad_names(self):
        for bad in ("", "Smith,", "a, b, c, d"):
            with self.assertRaises(CitationError):
                parse_name(bad)

    def test_initials_and_reference_name(self):
        self.assertEqual(initials("Jean-Paul"), "J.-P.")
        self.assertEqual(reference_name(parse_name("van Gogh, Vincent")), "van Gogh, V.")


class AuthorListTests(unittest.TestCase):
    def names(self, *texts):
        return [parse_name(t) for t in texts]

    def test_reference_lists(self):
        self.assertEqual(reference_authors(self.names("Smith, Jane")), "Smith, J.")
        self.assertEqual(reference_authors(self.names("Ames, Bo", "Bell, Cy", "Cole, Di")),
                         "Ames, B., Bell, C., & Cole, D.")

    def test_intext(self):
        self.assertEqual(intext_authors(self.names("Smith, Jane")), "Smith")
        self.assertEqual(intext_authors(self.names("Ames, Bo", "Bell, Cy", "Cole, Di")), "Ames et al.")


class PageTests(unittest.TestCase):
    def test_full(self):
        self.assertEqual(format_pages("321-28"), "321\u2013328")
        self.assertEqual(format_pages("12"), "12")

    def test_compact(self):
        self.assertEqual(format_pages("1496-1504", "compact"), "1496\u2013504")
        self.assertEqual(format_pages("71-78", "compact"), "71\u201378")

    def test_count(self):
        self.assertEqual(page_count("5-9"), 5)
        self.assertIsNone(page_count("xii"))


class BibliographyTests(unittest.TestCase):
    def test_order_and_format(self):
        bib = Bibliography([
            Entry(["Zola, Emile"], 1880, "The experimental novel"),
            Entry(["Adams, Ann"], 2001, "Why?", "Journal", "3", "10-12"),
        ])
        self.assertEqual(bib.keys(), ["adams2001", "zola1880"])
        self.assertEqual(bib.format(), [
            "Adams, A. (2001). Why? Journal, 3, 10\u201312.",
            "Zola, E. (1880). The experimental novel.",
        ])

    def test_disambiguation(self):
        bib = Bibliography([
            Entry(["Smith, Jane"], 2020, "Zebras", key="z"),
            Entry(["Smith, Jane"], 2020, "The apples", key="a"),
        ])
        self.assertEqual(bib.keys(), ["a", "z"])
        self.assertEqual(bib.cite("a"), "(Smith, 2020a)")
        self.assertEqual(bib.cite("z", "4"), "(Smith, 2020b, p. 4)")
        self.assertEqual(bib.cite_many(["z", "a"]), "(Smith, 2020a, 2020b)")
