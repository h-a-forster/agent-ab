import unittest

from filesort import SortError, compare, sort_names


class Ordering(unittest.TestCase):
    def check(self, expected):
        for rotation in range(len(expected)):
            shuffled = expected[rotation:] + expected[:rotation]
            self.assertEqual(sort_names(list(reversed(shuffled))), expected)
            self.assertEqual(sort_names(shuffled), expected)

    def test_example(self):
        self.assertEqual(sort_names(["b.txt", "a10.txt", "a9.txt", "docs/", "A9.txt"]),
                         ["docs/", "A9.txt", "a9.txt", "a10.txt", "b.txt"])

    def test_numbers_before_text(self):
        self.check(["1a", "a"])
        self.check(["10", "b"])
        self.check(["x2", "x10", "xa"])

    def test_numeric_value(self):
        self.check(["a9", "a09", "a10", "a100"])
        self.check(["0", "00", "1", "2", "10"])

    def test_punctuation_stripped(self):
        self.check(["a b", "a-b", "ab", "a_c"])
        self.check(["1", "1-2", "12"])
        self.check(["x", "x.", "x_-"])

    def test_extension(self):
        self.check(["a.md", "a.txt", "a-1.md", "a1.txt"])
        self.check(["report.txt", "report2.txt", "report-final.txt"])
        self.check(["a.b", "a.backup"])
        self.check(["data.gz", "data.tar.gz"])
        self.check(["v1.9", "v1.10"])

    def test_extension_rules(self):
        # "y-z" is not an extension, so "x.y-z" has stem "xyz" and sorts after "x.zz"
        self.check(["x.zz", "x.y-z"])
        # six characters: not an extension
        self.check(["n.a", "n.abcdef"])
        # a dot at index 0 of the bare name is not an extension separator
        self.check([".a", "..b"])
        self.check([".a.c", ".b"])

    def test_groups(self):
        self.check(["a/", "zeta/", ".git/", "b.txt", ".a.txt", ".env"])
        self.check(["z/", ".a/", "a", ".a"])

    def test_directories_have_no_extension(self):
        self.check(["v1/", "v1.2/", "v1.10/"])
        self.check(["d.a.x/", "d.b/"])

    def test_digit_lengths(self):
        self.check(["a1b1", "a1b01", "a01b1"])
        self.check(["f.mp3", "f.mp03"])
        self.check(["7", "07", "007"])

    def test_case_levels(self):
        self.check(["FILE", "File", "fIle", "file"])
        self.check(["b a", "B-a"])

    def test_ascii_only(self):
        self.check(["\u00c9b", "\u00e9a"])
        self.check(["a2", "a\u00b2"])
        self.check(["a3", "a\u0663"])


class Compare(unittest.TestCase):
    def test_values(self):
        self.assertEqual(compare("a", "a"), 0)
        self.assertEqual(compare("a2", "a10"), -1)
        self.assertEqual(compare("b", "a"), 1)
        self.assertEqual(compare("a1", "a01"), -1)
        self.assertEqual(compare("file", "File"), 1)
        self.assertEqual(compare("z/", "a"), -1)
        self.assertEqual(compare(".a", "b"), 1)

    def test_sort_names_keeps_duplicates_and_input(self):
        names = ["b", "a", "b", "A"]
        self.assertEqual(sort_names(names), ["A", "a", "b", "b"])
        self.assertEqual(names, ["b", "a", "b", "A"])
        self.assertEqual(sort_names([]), [])

    def test_errors(self):
        for bad in ["", "/", "a/b", "a//", "/a", 5, None]:
            with self.subTest(bad=bad):
                with self.assertRaises(SortError):
                    sort_names(["a", bad])
                with self.assertRaises(SortError):
                    compare(bad, "a")
        self.assertEqual(sort_names(["a/"]), ["a/"])
        self.assertTrue(issubclass(SortError, ValueError))


if __name__ == "__main__":
    unittest.main()
