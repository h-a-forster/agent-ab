import unittest

from addrnorm import Address, AddressError, dedupe, format_address, normalize


def A(number, street, unit, postcode, city, region):
    return Address(number, street, unit, postcode, city, region)


class Parts(unittest.TestCase):
    def test_separators_and_whitespace(self):
        expect = A("12", "Main Street", None, "1234 AB", "Lowtown", "Northmark")
        for text in ["Main St 12, 1234 AB Lowtown",
                     "  main   st\t12 \r\n\r\n 1234ab   LOWTOWN ",
                     "Main St 12,,\n, 1234 ab lowtown,",
                     "Main St. 12\r1234 AB Lowtown"]:
            self.assertEqual(normalize(text), expect, text)

    def test_part_count(self):
        for text in ["Main St 12 1234 AB Lowtown", "Main St 12, Apt 4, x, 1234 AB Lowtown", "", " , \n"]:
            with self.assertRaises(AddressError, msg=text):
                normalize(text)


class Units(unittest.TestCase):
    def test_unit_forms(self):
        cases = {
            "Main St 12 apt 4b, 1234 AB Lowtown": "4B",
            "Main St 12 APT. 7, 1234 AB Lowtown": "7",
            "Unit 3 Main St 12, 1234 AB Lowtown": "3",
            "Main Flat x St 12, 1234 AB Lowtown": "X",
            "Main St 12 #12a, 1234 AB Lowtown": "12A",
            "Main St 12, suite 900, 1234 AB Lowtown": "900",
            "Main St 12\n#0\n1234 AB Lowtown": "0",
        }
        for text, unit in cases.items():
            addr = normalize(text)
            self.assertEqual((addr.unit, addr.street, addr.number), (unit, "Main Street", "12"), text)

    def test_unit_errors(self):
        bad = [
            "Main St 12 apt, 1234 AB Lowtown",
            "Main St 12 apt 4-b, 1234 AB Lowtown",
            "Main St 12 #, 1234 AB Lowtown",
            "Main St 12 #4/5, 1234 AB Lowtown",
            "Main St 12 apt 4, unit 5, 1234 AB Lowtown",
            "Main St 12 apt 4 #5, 1234 AB Lowtown",
            "Main #5 St 12 apt 4, 1234 AB Lowtown",
            "flat 2 unit 3 Main St 12, 1234 AB Lowtown",
            "Main St 12, apt 4 rear, 1234 AB Lowtown",
            "Main St 12, rear, 1234 AB Lowtown",
            "Main St 12, apartment 4, 1234 AB Lowtown",
        ]
        for text in bad:
            with self.assertRaises(AddressError, msg=text):
                normalize(text)

    def test_unit_removed_before_number(self):
        addr = normalize("Main St 12 apt 4, 1234 AB Lowtown")
        self.assertEqual((addr.number, addr.unit), ("12", "4"))
        addr = normalize("12 Main St #3, 1234 AB Lowtown")
        self.assertEqual((addr.number, addr.street, addr.unit), ("12", "Main Street", "3"))


class Numbers(unittest.TestCase):
    def num(self, line):
        addr = normalize(line + ", 1234 AB Lowtown")
        return addr.number, addr.street

    def test_forms(self):
        self.assertEqual(self.num("12b main st"), ("12B", "Main Street"))
        self.assertEqual(self.num("12-B main st"), ("12B", "Main Street"))
        self.assertEqual(self.num("main st 12 b"), ("12B", "Main Street"))
        self.assertEqual(self.num("main st 12-14"), ("12-14", "Main Street"))
        self.assertEqual(self.num("7 5th avenue"), ("7", "5th Avenue"))
        self.assertEqual(self.num("5th ave 7"), ("7", "5th Avenue"))
        self.assertEqual(self.num("main 120"), ("120", "Main"))

    def test_errors(self):
        bad = ["main st", "12 main st 14", "12", "main st 14-12", "main st 14-14", "12 34",
               "main st 012", "main st 12 bc", "main st 12a b", "main st 0",
               "12-14b main st"]
        for line in bad:
            with self.assertRaises(AddressError, msg=line):
                normalize(line + ", 1234 AB Lowtown")

    def test_letter_only_attached_at_start(self):
        self.assertEqual(self.num("12 b street"), ("12", "B Street"))


class StreetNames(unittest.TestCase):
    def street(self, words):
        return normalize(words + " 1, 1234 AB Lowtown").street

    def test_abbreviations_only_last_word(self):
        self.assertEqual(self.street("st peter st."), "Saint Peter Street")
        self.assertEqual(self.street("St. Anne rd"), "Saint Anne Road")
        self.assertEqual(self.street("ave of the sq"), "Ave Of The Square")
        self.assertEqual(self.street("Long AV"), "Long Avenue")
        self.assertEqual(self.street("Elm Blvd."), "Elm Boulevard")
        self.assertEqual(self.street("Oak ln"), "Oak Lane")
        self.assertEqual(self.street("Kings ct"), "Kings Court")
        self.assertEqual(self.street("St"), "Street")
        self.assertEqual(self.street("st st"), "Saint Street")
        self.assertEqual(self.street("Main st.."), "Main St..")
        self.assertEqual(self.street("Main str"), "Main Str")

    def test_casing(self):
        self.assertEqual(self.street("LAAN VAN DER hoek"), "Laan van der Hoek")
        self.assertEqual(self.street("de RUYTER-kade"), "De Ruyter-Kade")
        self.assertEqual(self.street("saint-ANNE op zoom"), "Saint-Anne op Zoom")
        self.assertEqual(self.street("o'NEIL sq"), "O'neil Square")
        self.assertEqual(self.street("van-der weg"), "Van-Der Weg")


class Locality(unittest.TestCase):
    def loc(self, line):
        addr = normalize("Main St 1, " + line)
        return addr.postcode, addr.city, addr.region

    def test_postcode_positions_and_regions(self):
        self.assertEqual(self.loc("lowtown 2345cd"), ("2345 CD", "Lowtown", "Northmark"))
        self.assertEqual(self.loc("3000 xy port de mer"), ("3000 XY", "Port de Mer", "Southvale"))
        self.assertEqual(self.loc("high-water 5999 ZZ sv"), ("5999 ZZ", "High-Water", "Southvale"))
        self.assertEqual(self.loc("6100 AA Riverside WESTERBY"), ("6100 AA", "Riverside", "Westerby"))
        self.assertEqual(self.loc("Bay 7000 BB wb"), ("7000 BB", "Bay", "Westerby"))
        self.assertEqual(self.loc("8000 CC Dock eh"), ("8000 CC", "Dock", "Eastholm"))
        self.assertEqual(self.loc("9999 DD Far"), ("9999 DD", "Far", "Eastholm"))

    def test_region_word_alone_is_city(self):
        self.assertEqual(self.loc("1000 AA Westerby"), ("1000 AA", "Westerby", "Northmark"))
        self.assertEqual(self.loc("6000 AA Westerby Westerby"), ("6000 AA", "Westerby", "Westerby"))
        self.assertEqual(self.loc("1000 AA Westerby Northmark"), ("1000 AA", "Westerby", "Northmark"))

    def test_region_only_as_last_word(self):
        self.assertEqual(self.loc("1000 AA sv town"), ("1000 AA", "Sv Town", "Northmark"))

    def test_errors(self):
        bad = ["1234 SA Town", "1234 sd Town", "1234ss Town", "0123 AB Town", "123 AB Town",
               "12345 AB Town", "1234 ABC Town", "1234 AB", "Town", "1234 AB 5678 CD Town",
               "1234 AB Town SV", "6000 AA Town Eastholm", "X1234 AB Town", "1234 A Town",
               "1234-AB Town"]
        for line in bad:
            with self.assertRaises(AddressError, msg=line):
                normalize("Main St 1, " + line)

    def test_postcode_between_words(self):
        self.assertEqual(self.loc("upper 4000 ab lower"), ("4000 AB", "Upper Lower", "Southvale"))


class Formatting(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_address(normalize("12 main st, apt 4, 1234 ab lowtown")),
                         "Main Street 12, Unit 4\n1234 AB Lowtown\nNorthmark")
        self.assertEqual(format_address(A("1-3", "Long Avenue", None, "8000 CC", "Dock", "Eastholm")),
                         "Long Avenue 1-3\n8000 CC Dock\nEastholm")


class Dedupe(unittest.TestCase):
    def test_groups(self):
        texts = [
            "Main St 12, 1234 AB Lowtown",            # 0
            "garbage",                                 # 1
            "12 MAIN STREET\n1234ab lowtown nm",       # 2
            "Main St 12, apt 1, 1234 AB Lowtown",      # 3
            "Oak Ln 3, 6000 AA Bay",                   # 4
            "Main St 12 #1, 1234 AB Lowtown",          # 5
            "garbage",                                 # 6
            "3 oak lane, 6000aa BAY westerby",         # 7
            "Main St 12, 1234 AB Lowtown Westerby",    # 8 (region mismatch: invalid)
            "Oak Ln 3, 6000 AA Bay",                   # 9
            "Pine Rd 1, 1234 AB Lowtown",              # 10
        ]
        self.assertEqual(dedupe(texts), [[0, 2], [3, 5], [4, 7, 9]])
        self.assertEqual(dedupe([]), [])
        self.assertEqual(dedupe(["x", "x"]), [])


if __name__ == "__main__":
    unittest.main()
