import unittest
from datetime import date

from stocktake import Variance, reconcile


class Smoke(unittest.TestCase):
    def test_receive_and_count(self):
        res = reconcile("2024-01-02 RCV A1 SKU1 2cs L1 2025-01-01\n", "A1 SKU1 20ea\n",
                        {"SKU1": (12, None)}, date(2024, 6, 1))
        self.assertEqual(res.stock, {("A1", "SKU1", "L1"): 24})
        self.assertEqual(res.variances, [Variance("A1", "SKU1", 24, 20, -4)])


if __name__ == "__main__":
    unittest.main()
