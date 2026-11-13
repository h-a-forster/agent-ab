import unittest

from addrnorm import Address, normalize


class Smoke(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(normalize("Main St 12, 1234 AB Lowtown"),
                         Address("12", "Main Street", None, "1234 AB", "Lowtown", "Northmark"))


if __name__ == "__main__":
    unittest.main()
