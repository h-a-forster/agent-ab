import unittest
from decimal import Decimal

from auction import clear


class Basic(unittest.TestCase):
    def test_all_filled(self):
        r = clear("ann 3@10\nbob 2@8\n", 10)
        self.assertEqual(r.allocations, [("ann", 3), ("bob", 2)])
        self.assertEqual(r.clearing_price, Decimal("8"))
        self.assertEqual(r.unsold, 5)


if __name__ == "__main__":
    unittest.main()
