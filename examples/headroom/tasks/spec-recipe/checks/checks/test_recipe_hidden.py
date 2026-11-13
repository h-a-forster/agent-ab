import unittest

from recipe import RecipeError, scale


def one(line, factor="1", system="metric"):
    return scale(line, factor, system)


class Metric(unittest.TestCase):
    def test_example(self):
        self.assertEqual(scale("Dough\n1 1/2 cups flour\n2 eggs", "2", "metric"),
                         "Dough\n720 ml flour\n4 eggs")

    def test_volume(self):
        cases = [
            ("1 tsp vanilla", "1", "5 ml vanilla"), ("1/8 tsp salt", "1", "1 ml salt"),
            ("3 tbsp oil", "2", "90 ml oil"), ("1/2 cup milk", "1", "120 ml milk"),
            ("1 cup milk", "1/3", "80 ml milk"), ("1 1/3 cups milk", "1", "320 ml milk"),
            ("0.6 cup milk", "1", "145 ml milk"), ("102.5 ml milk", "1", "105 ml milk"),
            ("97.5 ml milk", "1", "98 ml milk"), ("4 cups stock", "1", "960 ml stock"),
            ("4 1/4 cups stock", "1", "1.02 l stock"), ("1 l water", "1.5", "1.5 l water"),
            ("1.004 l water", "1", "1 l water"), ("1.005 l water", "1", "1.01 l water"),
            ("0.3 ml bitters", "1", "1 ml bitters"), ("2/4 cup cream", "1", "120 ml cream"),
            ("1 l water", "0.06", "60 ml water"), ("3 l water", "0.02", "60 ml water"),
            ("1 l water", "1.0601", "1.06 l water"),
        ]
        for line, factor, want in cases:
            with self.subTest(line=line, factor=factor):
                self.assertEqual(one(line, factor), want)

    def test_unit_chosen_before_rounding(self):
        self.assertEqual(one("999.9 ml water"), "1000 ml water")
        self.assertEqual(one("99.6 ml water"), "100 ml water")
        self.assertEqual(one("9.9 g salt"), "10 g salt")
        self.assertEqual(one("999.5 g flour"), "1000 g flour")

    def test_mass(self):
        cases = [
            ("8 oz butter", "1", "225 g butter"), ("1 lb beef", "3", "1.34 kg beef"),
            ("0.25 oz yeast", "1", "7 g yeast"), ("1/4 oz yeast", "1.1", "7.5 g yeast"),
            ("12.5 g sugar", "1", "13 g sugar"), ("0.1 g saffron", "1", "0.5 g saffron"),
            ("2 kg potatoes", "0.5", "1 kg potatoes"), ("1 kg flour", "1/8", "125 g flour"),
            ("0.75 g salt", "1", "1 g salt"), ("0.7 g salt", "1", "0.5 g salt"),
            ("1 kg flour", "0.0006", "0.5 g flour"),
        ]
        for line, factor, want in cases:
            with self.subTest(line=line, factor=factor):
                self.assertEqual(one(line, factor), want)


class Us(unittest.TestCase):
    def test_volume(self):
        cases = [
            ("100 ml milk", "1", "3/8 cup milk"), ("250 ml milk", "1", "1 cup milk"),
            ("45 ml oil", "1", "3 tbsp oil"), ("20 ml oil", "1", "1 1/2 tbsp oil"),
            ("10 ml oil", "1", "2 tsp oil"), ("1 ml oil", "1", "1/4 tsp oil"),
            ("0.1 ml oil", "1", "1/8 tsp oil"), ("1 l water", "1", "4 1/8 cup water"),
            ("1 tbsp oil", "4", "1/4 cup oil"), ("1 tbsp oil", "3.9", "4 tbsp oil"),
            ("1 tsp salt", "3", "1 tbsp salt"), ("1 tsp salt", "2.9", "2 7/8 tsp salt"),
            ("18.75 ml stock", "1", "1 1/2 tbsp stock"), ("5/16 ml oil", "1", "1/8 tsp oil"),
            ("3/16 ml oil", "1", "1/8 tsp oil"), ("2 cups flour", "3/2", "3 cup flour"),
            ("1 cup flour", "1.5", "1 1/2 cup flour"), ("1 cup flour", "3/2", "1 1/2 cup flour"),
        ]
        for line, factor, want in cases:
            with self.subTest(line=line, factor=factor):
                self.assertEqual(one(line, factor, "us"), want)

    def test_mass(self):
        cases = [
            ("100 g cheese", "1", "3 1/2 oz cheese"), ("500 g beef", "1", "1 lb beef"),
            ("450 g beef", "1", "1 lb beef"), ("440 g beef", "1", "15 3/4 oz beef"),
            ("1 kg beef", "1", "2 1/4 lb beef"), ("3.5 g yeast", "1", "1/4 oz yeast"),
            ("1 g yeast", "1", "1/4 oz yeast"), ("2 lb pork", "1", "2 lb pork"),
            ("447.9 g flour", "1", "16 oz flour"),
        ]
        for line, factor, want in cases:
            with self.subTest(line=line, factor=factor):
                self.assertEqual(one(line, factor, "us"), want)


class CountAndPinch(unittest.TestCase):
    def test_count_ceiling(self):
        self.assertEqual(one("3 eggs", "0.5"), "2 eggs")
        self.assertEqual(one("3 eggs", "1/3"), "1 eggs")
        self.assertEqual(one("1 1/2 onions", "1", "us"), "2 onions")
        self.assertEqual(one("0.2 lemon"), "1 lemon")
        self.assertEqual(one("2 large eggs", "2.01"), "5 large eggs")

    def test_pinch(self):
        self.assertEqual(one("1 pinch salt", "0.25"), "1 pinch salt")
        self.assertEqual(one("2 pinches salt", "1.25", "us"), "3 pinch salt")
        self.assertEqual(one("2 Pinches salt", "3"), "6 pinch salt")
        self.assertEqual(one("1 pinch salt", "1.49"), "1 pinch salt")


class Lines(unittest.TestCase):
    def test_passthrough(self):
        text = "Salt to taste\n\n  Indented heading  \n1.5x batch\nStep 1/2: mix\n.5 cup x"
        self.assertEqual(scale(text, "2", "metric"), text)

    def test_whitespace_and_crlf(self):
        self.assertEqual(one("  2   cups\tflour  sifted "), "480 ml flour sifted")
        self.assertEqual(scale("a\r\n1 cup x\r\n", "1", "metric"), "a\n240 ml x\n")
        self.assertEqual(scale("Title \r\n\r\n", "1", "us"), "Title \n\n")

    def test_unit_aliases(self):
        cases = [("1 CUP x", "240 ml x"), ("1 Tbsp x", "15 ml x"), ("1 L x", "1 l x"),
                 ("1 teaspoons x", "5 ml x"), ("1 tablespoon x", "15 ml x"),
                 ("1 litres x", "1 l x"), ("1 liter x", "1 l x"), ("100 milliliters x", "100 ml x"),
                 ("1 lbs x", "450 g x"), ("1 pounds x", "450 g x"), ("1 ounce x", "28 g x"),
                 ("2 grams x", "2 g x"), ("1 kilograms x", "1 kg x"), ("1 KG x", "1 kg x")]
        for line, want in cases:
            with self.subTest(line=line):
                self.assertEqual(one(line), want)

    def test_unit_needs_name(self):
        self.assertEqual(one("2 gram flour"), "2 g flour")
        self.assertEqual(one("2 grammes flour"), "2 grammes flour")


class Errors(unittest.TestCase):
    def test_bad_lines(self):
        for line in ["2 cups", "2 g", "3", "1 1/2", "1/0 cup x", "1 1/0 cup x", "2 pinch"]:
            with self.subTest(line=line), self.assertRaises(RecipeError):
                one(line)

    def test_bad_factor_and_system(self):
        for factor in ["0", "0/3", "-1", "abc", "1 1/2", "1/0", "", ".5", "0.0"]:
            with self.subTest(factor=factor), self.assertRaises(RecipeError):
                scale("1 cup x", factor, "metric")
        for system in ["imperial", "Metric", "US", ""]:
            with self.subTest(system=system), self.assertRaises(RecipeError):
                scale("1 cup x", "1", system)

    def test_error_type(self):
        self.assertTrue(issubclass(RecipeError, ValueError))


if __name__ == "__main__":
    unittest.main()
