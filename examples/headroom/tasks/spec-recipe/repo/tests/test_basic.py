import unittest

from recipe import scale


class Basic(unittest.TestCase):
    def test_example(self):
        self.assertEqual(scale("Dough\n1 1/2 cups flour\n2 eggs", "2", "metric"),
                         "Dough\n720 ml flour\n4 eggs")


if __name__ == "__main__":
    unittest.main()
