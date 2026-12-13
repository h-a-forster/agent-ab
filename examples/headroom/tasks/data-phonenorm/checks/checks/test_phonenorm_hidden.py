import unittest

from phonenorm import Phone, PhoneError, dedupe, normalize

CAPITAL = "+29322345678"


def P(e164, kind, national, ext=None):
    return Phone(e164, kind, national, ext)


class Kinds(unittest.TestCase):
    def test_table(self):
        cases = {
            "071 234 5678": P("+293712345678", "mobile", "071 234 5678"),
            "0898765432": P("+293898765432", "mobile", "089 876 5432"),
            "0812 345 678": P("+293812345678", "mobile", "081 234 5678"),
            "02 234 5678": P(CAPITAL, "geographic", "02 234 5678"),
            "034 567 890": P("+29334567890", "geographic", "034 567 890"),
            "0599 99 999": P("+29359999999", "geographic", "059 999 999"),
            "0612 34 567": P("+29361234567", "geographic", "0612 34 567"),
            "0699-23-456": P("+29369923456", "geographic", "0699 23 456"),
            "0800 123 456": P("+293800123456", "tollfree", "0800 123 456"),
            "0900 654 321": P("+293900654321", "premium", "0900 654 321"),
        }
        for raw, expect in cases.items():
            self.assertEqual(normalize(raw), expect, raw)

    def test_invalid_nsns(self):
        bad = ["0712345678 9", "07123456", "02 234 567", "02 234 56789", "02 023 4567", "02 123 4567",
               "034 167 890", "0612 04 567", "0612 345 678", "0123 456 78", "0912 345 678", "0800 12 345",
               "0801 234 567", "0802 345 678", "0901 234 567", "0", "00", "07", "0 9 1234 5678",
               "0800 1234 567"]
        for raw in bad:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)


class Prefixes(unittest.TestCase):
    def test_international(self):
        self.assertEqual(normalize("+293 2 234 5678").e164, CAPITAL)
        self.assertEqual(normalize("00293 71 234 5678").national, "071 234 5678")
        self.assertEqual(normalize("+293 (0)2 234 5678").e164, CAPITAL)
        self.assertEqual(normalize("+293(0)34-567-890").e164, "+29334567890")
        self.assertEqual(normalize("00 293 / (0) 612 34567").e164, "+29361234567")
        self.assertEqual(normalize("+293800123456").kind, "tollfree")

    def test_international_errors(self):
        bad = ["+44 20 7946 0000", "0044 20 7946 0000", "+293 0 2 234 5678", "+293 02 2345678",
               "+ 293 2 234 5678", "+293 2 (0)234 5678", "29+3 2 234 5678", "++293 22345678",
               "(0)+293 22345678", "+", "+293 02 234 (0)567"]
        for raw in bad:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)

    def test_parentheses(self):
        self.assertEqual(normalize("(02) 234 5678").e164, CAPITAL)
        self.assertEqual(normalize("(0)2 234 5678").e164, CAPITAL)
        self.assertEqual(normalize("0(612)34 567").e164, "+29361234567")
        for raw in ["(02 234 5678", "02) 234 5678", "(02) (234) 5678", "(02345) 678 90", "() 02 234 5678",
                    "(0 2) 234 5678", ")02( 234 5678", "(a2) 234 5678"]:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)

    def test_characters(self):
        self.assertEqual(normalize("  02.234/5678  ").e164, CAPITAL)
        for raw in ["02_234_5678", "02,234,5678", "02 234 5678!", "02 234 5678é", "02 234 5678 +",
                    "", "   "]:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)


class Local(unittest.TestCase):
    def test_default_area(self):
        self.assertEqual(normalize("234 5678", "2").e164, CAPITAL)
        self.assertEqual(normalize("567-890", "34").e164, "+29334567890")
        self.assertEqual(normalize("34 567", "612").national, "0612 34 567")
        self.assertEqual(normalize("071 234 5678", "2").kind, "mobile")

    def test_local_errors(self):
        for raw, area in [("234 5678", None), ("234 567", "2"), ("2345 678", "34"), ("234 567", "612"),
                          ("712345678", "2"), ("123 4567", "2"), ("22345678", "2")]:
            with self.assertRaises(PhoneError, msg=(raw, area)):
                normalize(raw, area)

    def test_bad_default_area(self):
        for area in ["3", "29", "60", "700", "02", "6000", "", 2, "x"]:
            with self.assertRaises(ValueError, msg=repr(area)):
                normalize("02 234 5678", area)
        for area in ["2", "30", "59", "600", "699"]:
            self.assertEqual(normalize("02 234 5678", area).e164, CAPITAL)


class ShortCodes(unittest.TestCase):
    def test_short(self):
        self.assertEqual(normalize("112"), P(None, "short", "112"))
        self.assertEqual(normalize(" 1-1-8 "), P(None, "short", "118"))
        self.assertEqual(normalize("112", "2"), P(None, "short", "112"))
        for raw in ["0112", "+293112", "212", "1120", "11", "112 x5", "1A2"]:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)


class Extensions(unittest.TestCase):
    def test_forms(self):
        cases = {"02 234 5678 x12": "12", "02 234 5678 X 12": "12", "02 234 5678 ext. 345": "345",
                 "02 234 5678 EXT9": "9", "02 234 5678 #123456": "123456", "02 234 5678;ext=77": "77",
                 "02 234 5678   ext 0": "0", "02 234 5678\tx\t5": "5"}
        for raw, ext in cases.items():
            phone = normalize(raw)
            self.assertEqual((phone.e164, phone.extension), (CAPITAL, ext), raw)

    def test_not_extensions(self):
        for raw in ["02 234 5678x12", "02 234 5678 x1234567", "02 234 5678 x", "02 234 5678 ext.",
                    "02 234 5678 x 12 3", "02 234 5678;ext=", "02 234 5678 ;ext=12a"]:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)


class Vanity(unittest.TestCase):
    def test_letters(self):
        self.assertEqual(normalize("0800 FLOWER"), P("+293800356937", "tollfree", "0800 356 937"))
        self.assertEqual(normalize("0800 flowers"), P("+293800356937", "tollfree", "0800 356 937"))
        self.assertEqual(normalize("+293 900 GAME-ON-NOW"), P("+293900426366", "premium", "0900 426 366"))
        self.assertEqual(normalize("0800 PQRS TU x5"), P("+293800777788", "tollfree", "0800 777 788", "5"))
        self.assertEqual(normalize("0800 WXYZ 99"), P("+293800999999", "tollfree", "0800 999 999"))

    def test_extra_digits_only_from_letters(self):
        for raw in ["0800 234 5678", "0800 CALL 12 34", "0800 1234 5A6", "0900 ABC DEF 1"]:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)
        self.assertEqual(normalize("0800 12345 6A").e164, "+293800123456")
        self.assertEqual(normalize("0800 12345 6AB").e164, "+293800123456")

    def test_letters_elsewhere(self):
        for raw in ["02 234 HELP", "07 TAXI 5678", "0 HELLO 12 34", "0612 34 ABC"]:
            with self.assertRaises(PhoneError, msg=raw):
                normalize(raw)
        with self.assertRaises(PhoneError):
            normalize("ABC 4567", "2")


class Dedupe(unittest.TestCase):
    def test_groups(self):
        raws = ["02 234 5678",            # 0
                "+293 (0)2 234-5678",     # 1
                "nonsense",               # 2
                "234 5678",               # 3 local
                "02 234 5678 x1",         # 4
                "0800 FLOWER",            # 5
                "00293 800 356 937",      # 6
                "112",                    # 7
                "1 1 2",                  # 8
                "02 234 5678 ext 1",      # 9
                "0123",                   # 10
                "071 234 5678"]           # 11
        self.assertEqual(dedupe(raws, "2"), ([[0, 1, 3], [4, 9], [5, 6], [7, 8]], [2, 10]))
        self.assertEqual(dedupe(raws), ([[0, 1], [4, 9], [5, 6], [7, 8]], [2, 3, 10]))
        self.assertEqual(dedupe([]), ([], []))
        with self.assertRaises(ValueError):
            dedupe(raws, "7")


if __name__ == "__main__":
    unittest.main()
