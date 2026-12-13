import unittest

from phonenorm import Phone, normalize


class Smoke(unittest.TestCase):
    def test_capital(self):
        self.assertEqual(normalize("02 234 5678"), Phone("+29322345678", "geographic", "02 234 5678", None))


if __name__ == "__main__":
    unittest.main()
