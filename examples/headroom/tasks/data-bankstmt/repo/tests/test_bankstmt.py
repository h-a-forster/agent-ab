import unittest
from decimal import Decimal

from bankstmt import parse_statement

TEXT = """\
Period: 28 Dec 2023 to 27 Jan 2024
Date    Description                        Debit      Credit      Balance
Opening balance                                                  1,234.56
29 Dec  CARD 1234 COUNTDOWN                45.60                 1,188.96
Closing balance                                                  1,188.96
"""


class Smoke(unittest.TestCase):
    def test_one_transaction(self):
        st = parse_statement(TEXT)
        self.assertEqual(st.errors, [])
        (t,) = st.transactions
        self.assertEqual((t.description, t.amount, t.balance),
                         ("CARD 1234 COUNTDOWN", Decimal("-45.60"), Decimal("1188.96")))


if __name__ == "__main__":
    unittest.main()
