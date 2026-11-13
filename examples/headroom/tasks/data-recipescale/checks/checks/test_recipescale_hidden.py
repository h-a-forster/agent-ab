import unittest
from fractions import Fraction as F

from recipescale import IngredientError, scale


def one(line, factor=1, mode="original"):
    out = scale(line, factor, mode)
    if len(out) != 1:
        raise AssertionError(out)
    return out[0]


class Arguments(unittest.TestCase):
    def test_bad_factor_and_mode(self):
        for factor in (0, -1, 1.5, True, "2", F(0), F(-1, 2), None):
            with self.assertRaises(ValueError, msg=repr(factor)):
                scale("1 cup flour", factor)
        with self.assertRaises(ValueError):
            scale("1 cup flour", 1, "imperial")
        self.assertEqual(scale("1 cup flour", F(1, 2)), ["1/2 cup flour"])


class Lines(unittest.TestCase):
    def test_passthrough_headers_blank(self):
        text = "For the   sauce:\n\n   \nSalt to taste\n  Pepper,   freshly   ground \r\na 2 cups thing\n"
        self.assertEqual(scale(text, 3), ["For the sauce:", "Salt to taste", "Pepper, freshly ground",
                                          "a 2 cups thing"])
        self.assertEqual(scale("", 2), [])

    def test_name_and_note(self):
        self.assertEqual(one("1 Tbsp. butter ,  softened"), "1 tbsp butter, softened")
        self.assertEqual(one("2 large eggs, beaten, at room temp"), "2 large eggs, beaten, at room temp")
        self.assertEqual(one("2 eggs,"), "2 eggs")
        self.assertEqual(one("2 to taste"), "2 to taste")
        self.assertEqual(one("2 to taste", 2), "4 to taste")


class Numbers(unittest.TestCase):
    def test_forms(self):
        cases = {
            "1 1/2 cups flour": "1 1/2 cups flour",
            "1½ cups flour": "1 1/2 cups flour",
            "1 ½ cup flour": "1 1/2 cups flour",
            "½ cup milk": "1/2 cup milk",
            "0.75 cup milk": "3/4 cup milk",
            "2/4 tsp salt": "1/2 tsp salt",
            "1 cup sugar": "1 cup sugar",
            "3 eggs": "3 eggs",
            "2 c. water": "2 cups water",
            "2 CUPS water": "2 cups water",
            "1 can tomatoes": "1 can tomatoes",
            "2 Cans tomatoes": "2 cans tomatoes",
            "1 1/3 cups oats": "1 3/8 cups oats",
            "⅓ cup oil": "3/8 cup oil",
            "2 ¾ lbs potatoes": "2 3/4 lb potatoes",
            "10 Grams yeast": "10 g yeast",
            "3 teaspoons sugar": "3 tsp sugar",
        }
        for line, expect in cases.items():
            self.assertEqual(one(line), expect, line)

    def test_count_unit_plurals(self):
        self.assertEqual(one("1 pinch salt", 3), "3 pinches salt")
        self.assertEqual(one("1 clove garlic", F(3, 2)), "1 1/2 cloves garlic")
        self.assertEqual(one("2 cloves garlic", F(1, 2)), "1 clove garlic")

    def test_rounding(self):
        self.assertEqual(one("1/16 tsp salt"), "1/8 tsp salt")
        self.assertEqual(one("1/20 tsp salt"), "1/8 tsp salt")
        self.assertEqual(one("5/16 tsp salt"), "3/8 tsp salt")
        self.assertEqual(one("1 cup flour", F(1, 3)), "3/8 cup flour")
        self.assertEqual(one("1/3 cup flour", 3), "1 cup flour")
        self.assertEqual(one("7/16 cup flour", 2), "7/8 cup flour")
        self.assertEqual(one("2.25 g salt"), "2.5 g salt")
        self.assertEqual(one("10.5 g salt"), "11 g salt")
        self.assertEqual(one("0.2 g saffron"), "0.5 g saffron")
        self.assertEqual(one("1500 ml stock"), "1500 ml stock")


class Ranges(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(one("2-3 cloves garlic, minced", 2), "4-6 cloves garlic, minced")
        self.assertEqual(one("1/2-1 cup cream"), "1/2-1 cup cream")
        self.assertEqual(one("1 1/2 to 2 cups stock"), "1 1/2-2 cups stock")
        self.assertEqual(one("2 - 3 tbsp oil"), "2-3 tbsp oil")
        self.assertEqual(one("½-¾ tsp chili"), "1/2-3/4 tsp chili")
        self.assertEqual(one("1/20-1/16 tsp salt"), "1/8 tsp salt")
        self.assertEqual(one("1-2 eggs", F(1, 2)), "1/2-1 eggs")

    def test_errors(self):
        for line in ["3-2 cups flour", "2 to 2 cups flour", "1 1/2 - 1 cup flour"]:
            with self.assertRaises(IngredientError, msg=line):
                scale(line, 1)


class Errors(unittest.TestCase):
    def test_bad_ingredients(self):
        for line in ["0 cups flour", "0/4 tsp salt", "1/0 tsp salt", "2 cups", "2 cups ,", "2",
                     "1 1/2", "0.0 g salt", "1-0 cups milk"]:
            with self.assertRaises(IngredientError, msg=line):
                scale("Salt to taste\n" + line, 1)


class Metric(unittest.TestCase):
    def test_conversions(self):
        cases = {
            "1 cup milk": "240 ml milk",
            "1 tbsp oil": "15 ml oil",
            "1/3 tsp salt": "1.5 ml salt",
            "1/2 tsp salt": "2.5 ml salt",
            "5 cups water": "1.2 l water",
            "4 1/6 cups water": "1 l water",
            "8 oz cheese": "227 g cheese",
            "2 lb beef": "907 g beef",
            "2.205 lb beef": "1 kg beef",
            "3 kg flour": "3 kg flour",
            "250 g butter": "250 g butter",
            "1500 ml stock": "1.5 l stock",
            "0.3 g yeast": "0.5 g yeast",
            "9.75 g sugar": "10 g sugar",
            "2.0005 l stock": "2.001 l stock",
            "2 cloves garlic": "2 cloves garlic",
            "3 eggs": "3 eggs",
            "1 3/4 cups rice": "420 ml rice",
        }
        for line, expect in cases.items():
            self.assertEqual(one(line, 1, "metric"), expect, line)

    def test_ranges(self):
        self.assertEqual(one("3-5 cups stock", 1, "metric"), "0.72-1.2 l stock")
        self.assertEqual(one("1-2 tbsp oil", 1, "metric"), "15-30 ml oil")
        self.assertEqual(one("1-1.001 kg flour", 1, "metric"), "1-1.001 kg flour")
        self.assertEqual(one("3/16-1/4 g salt", 1, "metric"), "0.5 g salt")

    def test_scaled_then_converted(self):
        self.assertEqual(one("1/3 cup oil", 2, "metric"), "160 ml oil")
        self.assertEqual(one("1/4 tsp salt", F(1, 2), "metric"), "0.5 ml salt")


class Us(unittest.TestCase):
    def test_conversions(self):
        cases = {
            "250 ml milk": "1 cup milk",
            "10 ml vanilla": "2 tsp vanilla",
            "20 ml lemon juice": "1 3/8 tbsp lemon juice",
            "59 ml water": "3 7/8 tbsp water",
            "60 ml water": "1/4 cup water",
            "15 ml oil": "1 tbsp oil",
            "14.9 ml oil": "3 tsp oil",
            "500 g flour": "1 1/8 lb flour",
            "100 g cheese": "3 1/2 oz cheese",
            "1 kg potatoes": "2 1/4 lb potatoes",
            "16 oz pasta": "1 lb pasta",
            "3 tsp sugar": "1 tbsp sugar",
            "300 ml cream": "1 1/4 cups cream",
            "2 pinches salt": "2 pinches salt",
            "1 l stock": "4 1/8 cups stock",
        }
        for line, expect in cases.items():
            self.assertEqual(one(line, 1, "us"), expect, line)
        self.assertEqual(one("1 tsp vanilla", 2, "us"), "2 tsp vanilla")
        self.assertEqual(one("1 tsp vanilla", 3, "us"), "1 tbsp vanilla")

    def test_ranges(self):
        self.assertEqual(one("10-20 ml milk", 1, "us"), "5/8-1 3/8 tbsp milk")
        self.assertEqual(one("1-5 tbsp butter", 1, "us"), "1/8-3/8 cup butter")
        self.assertEqual(one("400-500 g beef", 1, "us"), "7/8-1 1/8 lb beef")


class Recipe(unittest.TestCase):
    def test_whole_recipe(self):
        text = ("Pancakes:\n"
                "1 1/2 cups flour\n"
                "3 1/2 tsp baking powder\n"
                "1 tbsp sugar\n"
                "1 1/4 cups milk, warm\n"
                "1 egg\n"
                "3 tbsp butter, melted\n"
                "Salt, a pinch\n")
        self.assertEqual(scale(text, F(2, 3), "metric"), [
            "Pancakes:", "240 ml flour", "12 ml baking powder", "10 ml sugar", "200 ml milk, warm",
            "5/8 egg", "30 ml butter, melted", "Salt, a pinch"])


if __name__ == "__main__":
    unittest.main()
