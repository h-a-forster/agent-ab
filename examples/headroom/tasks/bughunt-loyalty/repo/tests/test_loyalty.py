import unittest
from datetime import date

from loyalty import Account, InsufficientPoints, LoyaltyError, expiry_for, format_statement, quote, statement

D = date


class RuleTests(unittest.TestCase):
    def test_quote(self):
        self.assertEqual(quote([("grocery", 1000), ("fuel", 1000)], "bronze"), 30)
        self.assertEqual(quote([("grocery", 1000)], "gold"), 15)
        self.assertEqual(quote([("giftcard", 5000)], "gold"), 0)

    def test_bad_lines(self):
        for lines in ([], [("toys", 100)], [("grocery", 0)], [("grocery", 1.5)]):
            with self.assertRaises(LoyaltyError):
                quote(lines, "bronze")

    def test_expiry(self):
        self.assertEqual(expiry_for(D(2024, 1, 15)), D(2025, 1, 31))
        self.assertEqual(expiry_for(D(2024, 12, 1)), D(2025, 12, 31))


class AccountTests(unittest.TestCase):
    def test_purchase_and_balance(self):
        a = Account("M1")
        self.assertEqual(a.purchase(D(2024, 3, 2), [("grocery", 4000), ("fuel", 3000)], "T1"), 100)
        self.assertEqual(a.balance(D(2024, 3, 2)), 100)
        with self.assertRaises(LoyaltyError):
            a.purchase(D(2024, 3, 3), [("grocery", 100)], "T1")

    def test_tier_upgrade(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 10), [("electronics", 60000)], "T1")
        self.assertEqual(a.tier_on(D(2024, 1, 10)), "silver")
        self.assertEqual(a.purchase(D(2024, 1, 11), [("grocery", 2000)], "T2"), 25)
        self.assertEqual(a.next_tier_gap(D(2024, 1, 11)), ("gold", 88000))

    def test_redeem(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 10), [("electronics", 60000)], "T1")
        self.assertEqual(a.redeem(D(2024, 2, 1), 500), "R1")
        self.assertEqual(a.balance(D(2024, 2, 1)), 100)
        with self.assertRaises(InsufficientPoints):
            a.redeem(D(2024, 2, 2), 500)
        with self.assertRaises(LoyaltyError):
            a.redeem(D(2024, 2, 2), 150)

    def test_date_order(self):
        a = Account("M1")
        a.purchase(D(2024, 5, 1), [("grocery", 100)], "T1")
        with self.assertRaises(LoyaltyError):
            a.balance(D(2024, 4, 30))

    def test_statement(self):
        a = Account("M-001")
        a.purchase(D(2024, 3, 2), [("grocery", 4000), ("fuel", 3000)], "T1")
        text = format_statement(statement(a, D(2024, 3, 2)))
        self.assertEqual(text.split("\n")[:3], [
            "Member M-001 - 2024-03-02", "Tier: bronze (70.00 qualifying)", "Spend 430.00 more for silver"])
