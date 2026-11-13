import unittest

from recipescale import scale


class Smoke(unittest.TestCase):
    def test_double(self):
        self.assertEqual(scale("1 cup flour\n2 eggs\n", 2), ["2 cups flour", "4 eggs"])


if __name__ == "__main__":
    unittest.main()
