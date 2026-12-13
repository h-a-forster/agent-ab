import unittest
from datetime import date
from decimal import Decimal

from batchfile import read_file

LINES = [
    "H20240301BATCH1EUR",
    "D0000000000Alice" + " " * 25 + "0000001000{" + " " * 8 + "CRINV-1",
    "T000001" + "0" * 13 + "00000000001000{",
]


class Smoke(unittest.TestCase):
    def test_one_entry(self):
        res = read_file("\n".join(LINES) + "\n")
        self.assertEqual(res.errors, [])
        (batch,) = res.batches
        self.assertEqual((batch.batch_id, batch.date, batch.currency, batch.status),
                         ("BATCH1", date(2024, 3, 1), "EUR", "accepted"))
        (entry,) = batch.entries
        self.assertEqual((entry.account, entry.name, entry.amount, entry.value_date, entry.reference),
                         ("0000000000", "Alice", Decimal("100.00"), date(2024, 3, 1), "INV-1"))


if __name__ == "__main__":
    unittest.main()
