import unittest
from datetime import date
from fractions import Fraction

from loyalty import (Account, InsufficientPoints, LoyaltyError, expiry_for, format_statement, line_points, quote,
                     round_half_away, statement)

D = date


# 1. Rolling window is 365 days -------------------------------------------------------------------
class Window(unittest.TestCase):
    def acct(self):
        a = Account("M1")
        a.purchase(D(2023, 1, 1), [("electronics", 60000)], "T1")
        return a

    def test_tier_on_boundary(self):
        a = self.acct()
        self.assertEqual(a.tier_on(D(2023, 12, 31)), "silver")
        self.assertEqual(a.tier_on(D(2024, 1, 1)), "bronze")
        self.assertEqual(a.qualifying_spend(D(2023, 12, 31)), 60000)
        self.assertEqual(a.qualifying_spend(D(2024, 1, 1)), 0)

    def test_leap_year_window(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 1), [("grocery", 30000)], "A")
        a.purchase(D(2024, 1, 2), [("grocery", 25000)], "B")
        self.assertEqual(a.qualifying_spend(D(2024, 12, 30)), 55000)
        self.assertEqual(a.qualifying_spend(D(2024, 12, 31)), 25000)
        self.assertEqual(a.tier_on(D(2024, 12, 31)), "bronze")

    def test_next_tier_gap(self):
        a = self.acct()
        self.assertEqual(a.next_tier_gap(D(2023, 12, 31)), ("gold", 90000))
        self.assertEqual(a.next_tier_gap(D(2024, 1, 1)), ("silver", 50000))

    def test_purchase_multiplier(self):
        a = self.acct()
        self.assertEqual(a.preview(D(2024, 1, 1), [("grocery", 2000)]), 25)
        self.assertEqual(a.preview(D(2024, 1, 2), [("grocery", 2000)]), 20)
        self.assertEqual(a.purchase(D(2024, 1, 2), [("grocery", 2000)], "T2"), 20)

    def test_statement_tier(self):
        a = self.acct()
        st = statement(a, D(2024, 1, 1))
        self.assertEqual(st.tier, "bronze")
        self.assertEqual(st.qualifying_spend, 0)
        self.assertEqual(st.next_tier, ("silver", 50000))


# 2. Half points round away from zero -------------------------------------------------------------
class Rounding(unittest.TestCase):
    def test_round_half_away(self):
        self.assertEqual(round_half_away(Fraction(5, 2)), 3)
        self.assertEqual(round_half_away(Fraction(-5, 2)), -3)
        self.assertEqual(round_half_away(Fraction(25, 2)), 13)
        self.assertEqual(round_half_away(Fraction(7, 2)), 4)
        self.assertEqual(round_half_away(Fraction(9, 4)), 2)
        self.assertEqual(round_half_away(Fraction(-11, 4)), -3)
        self.assertEqual(round_half_away(0), 0)

    def test_line_points_and_quote(self):
        self.assertEqual(line_points("grocery", 250, Fraction(1)), 3)
        self.assertEqual(line_points("grocery", -250, Fraction(1)), -3)
        self.assertEqual(line_points("grocery", 1000, Fraction(5, 4)), 13)
        self.assertEqual(quote([("grocery", 250)], "bronze"), 3)
        self.assertEqual(quote([("grocery", 1000)], "silver"), 13)
        self.assertEqual(quote([("grocery", 4250), ("fuel", 3000)], "bronze"), 103)

    def test_lines_rounded_separately(self):
        self.assertEqual(quote([("grocery", 140), ("grocery", 140)], "bronze"), 2)
        self.assertEqual(quote([("grocery", 150), ("grocery", 150)], "bronze"), 4)

    def test_purchase_and_preview(self):
        a = Account("M1")
        self.assertEqual(a.preview(D(2024, 3, 2), [("grocery", 4250), ("fuel", 3000)]), 103)
        self.assertEqual(a.purchase(D(2024, 3, 2), [("grocery", 4250), ("fuel", 3000)], "T1"), 103)
        self.assertEqual(a.balance(D(2024, 3, 2)), 103)

    def test_refund_mirror(self):
        a = Account("M1")
        a.purchase(D(2024, 3, 2), [("grocery", 4250), ("dining", 50)], "T1")
        self.assertEqual(a.refund(D(2024, 3, 3), "T1", [("grocery", 250)]), -3)
        self.assertEqual(a.refund(D(2024, 3, 3), "T1", [("grocery", 1500)]), -15)
        self.assertEqual(a.balance(D(2024, 3, 3)), 45 - 18)


# 3. Points usable on their expiry date -----------------------------------------------------------
class ExpiryInclusive(unittest.TestCase):
    def acct(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 15), [("electronics", 60000)], "T1")  # 600, expires 2025-01-31
        return a

    def test_balance(self):
        a = self.acct()
        self.assertEqual(a.balance(D(2025, 1, 31)), 600)
        self.assertEqual(a.balance(D(2025, 2, 1)), 0)

    def test_redeem_on_expiry_date(self):
        a = self.acct()
        self.assertEqual(a.redeem(D(2025, 1, 31), 600), "R1")
        self.assertEqual(a.balance(D(2025, 1, 31)), 0)

    def test_expiring_includes_today(self):
        a = self.acct()
        self.assertEqual(a.expiring(D(2025, 1, 31), 0), [(D(2025, 1, 31), 600)])
        self.assertEqual(a.expiring(D(2025, 1, 1), 30), [(D(2025, 1, 31), 600)])
        self.assertEqual(a.expiring(D(2025, 1, 1), 29), [])

    def test_one_day_bonus(self):
        a = Account("M1")
        a.award_bonus(D(2024, 6, 1), 500, 1)
        self.assertEqual(a.balance(D(2024, 6, 1)), 500)
        self.assertEqual(a.redeem(D(2024, 6, 1), 500), "R1")
        b = Account("M2")
        b.award_bonus(D(2024, 6, 1), 700, 10)
        self.assertEqual(b.balance(D(2024, 6, 10)), 700)
        self.assertEqual(b.balance(D(2024, 6, 11)), 0)

    def test_statement_on_expiry_date(self):
        a = self.acct()
        st = statement(a, D(2025, 1, 31))
        self.assertEqual(st.balance, 600)
        self.assertEqual(st.expiring, [(D(2025, 1, 31), 600)])


# 4. Consumption order is by expiry date ----------------------------------------------------------
class ConsumptionOrder(unittest.TestCase):
    def acct(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 10), [("electronics", 60000)], "T1")  # 600, expires 2025-01-31
        a.award_bonus(D(2024, 2, 1), 500, 30)                        # expires 2024-03-01
        return a

    def test_redeem_takes_soonest_expiry(self):
        a = self.acct()
        a.redeem(D(2024, 2, 10), 500)
        self.assertEqual(a.balance(D(2024, 2, 10)), 600)
        self.assertEqual(a.balance(D(2024, 3, 2)), 600)
        self.assertEqual(a.expiring(D(2024, 2, 10), 30), [])

    def test_partial(self):
        a = self.acct()
        a.redeem(D(2024, 2, 10), 700)
        self.assertEqual(a.balance(D(2024, 2, 10)), 400)
        self.assertEqual(a.balance(D(2024, 3, 2)), 400)
        self.assertEqual(a.expiring(D(2025, 1, 2), 30), [(D(2025, 1, 31), 400)])

    def test_refund_deduction_order(self):
        a = self.acct()
        self.assertEqual(a.refund(D(2024, 2, 5), "T1", [("electronics", 30000)]), -300)
        self.assertEqual(a.expiring(D(2024, 2, 5), 30), [(D(2024, 3, 1), 200)])
        self.assertEqual(a.balance(D(2024, 3, 2)), 600)

    def test_later_purchase_expiring_sooner_is_used_first(self):
        a = Account("M1")
        a.purchase(D(2024, 5, 1), [("electronics", 50000)], "T1")      # 500, expires 2025-05-31
        a.award_bonus(D(2024, 5, 2), 500, 365)                          # expires 2025-05-01
        a.redeem(D(2024, 6, 1), 500)
        self.assertEqual(a.expiring(D(2025, 5, 1), 30), [(D(2025, 5, 31), 500)])


# 5. Reversals restore the original lots -----------------------------------------------------------
class Reversal(unittest.TestCase):
    def test_original_expiry_kept(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 15), [("electronics", 60000)], "T1")  # expires 2025-01-31
        rid = a.redeem(D(2024, 6, 1), 500)
        self.assertEqual(a.reverse_redemption(D(2024, 7, 1), rid), 500)
        self.assertEqual(a.balance(D(2024, 7, 1)), 600)
        self.assertEqual(a.expiring(D(2025, 1, 1), 30), [(D(2025, 1, 31), 600)])
        self.assertEqual(a.balance(D(2025, 2, 1)), 0)

    def test_split_across_lots(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 10), [("electronics", 60000)], "T1")
        a.award_bonus(D(2024, 2, 1), 500, 30)
        rid = a.redeem(D(2024, 2, 10), 700)
        a.reverse_redemption(D(2024, 2, 20), rid)
        self.assertEqual(a.expiring(D(2024, 2, 20), 30), [(D(2024, 3, 1), 500)])
        self.assertEqual(a.balance(D(2024, 3, 2)), 600)

    def test_restored_to_expired_lot_stays_expired(self):
        a = Account("M1")
        a.award_bonus(D(2024, 1, 1), 500, 10)
        rid = a.redeem(D(2024, 1, 5), 500)
        a.reverse_redemption(D(2024, 2, 1), rid)
        self.assertEqual(a.balance(D(2024, 2, 1)), 0)
        with self.assertRaises(InsufficientPoints):
            a.redeem(D(2024, 2, 1), 500)

    def test_reverse_errors(self):
        a = Account("M1")
        a.award_bonus(D(2024, 1, 1), 500, 10)
        rid = a.redeem(D(2024, 1, 5), 500)
        a.reverse_redemption(D(2024, 1, 6), rid)
        with self.assertRaises(LoyaltyError):
            a.reverse_redemption(D(2024, 1, 6), rid)
        with self.assertRaises(LoyaltyError):
            a.reverse_redemption(D(2024, 1, 6), "R9")
        self.assertEqual(a.balance(D(2024, 1, 6)), 500)


# Regression: documented behaviour -------------------------------------------------------------------
class RulesRegression(unittest.TestCase):
    def test_rates_and_tiers(self):
        lines = [("grocery", 1000), ("fuel", 1000), ("dining", 1000), ("electronics", 1000), ("giftcard", 1000)]
        self.assertEqual(quote(lines, "bronze"), 70)
        self.assertEqual(quote(lines, "gold"), 105)
        self.assertEqual(quote([("dining", 50)], "silver"), 2)
        with self.assertRaises(LoyaltyError):
            quote(lines, "platinum")
        for bad in ([], [("toys", 100)], [("grocery", -5)], [("grocery", True)]):
            with self.assertRaises(LoyaltyError):
                quote(bad, "bronze")

    def test_thresholds_inclusive(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 1), [("grocery", 49999)], "A")
        self.assertEqual(a.tier_on(D(2024, 1, 1)), "bronze")
        a.purchase(D(2024, 1, 2), [("grocery", 1)], "B")
        self.assertEqual(a.tier_on(D(2024, 1, 2)), "silver")
        a.purchase(D(2024, 1, 3), [("grocery", 100000)], "C")
        self.assertEqual(a.tier_on(D(2024, 1, 3)), "gold")
        self.assertIsNone(a.next_tier_gap(D(2024, 1, 3)))

    def test_purchase_uses_previous_day_tier(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 1), [("grocery", 60000)], "A")
        self.assertEqual(a.purchase(D(2024, 1, 1), [("grocery", 1000)], "B"), 10)
        self.assertEqual(a.purchase(D(2024, 1, 2), [("grocery", 1000)], "C"), 13)

    def test_giftcards_do_not_qualify(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 1), [("giftcard", 90000), ("grocery", 100)], "A")
        self.assertEqual(a.qualifying_spend(D(2024, 1, 1)), 100)
        self.assertEqual(a.balance(D(2024, 1, 1)), 1)

    def test_expiry_for(self):
        self.assertEqual(expiry_for(D(2024, 2, 29)), D(2025, 2, 28))
        self.assertEqual(expiry_for(D(2023, 2, 1)), D(2024, 2, 29))
        self.assertEqual(expiry_for(D(2024, 12, 31)), D(2025, 12, 31))


class AccountRegression(unittest.TestCase):
    def test_refund_rules(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 1), [("grocery", 60000)], "A")          # bronze, 600
        a.purchase(D(2024, 1, 2), [("grocery", 2000), ("fuel", 400)], "B")  # silver: 25 + 10
        self.assertEqual(a.refund(D(2024, 1, 3), "B", [("grocery", 2000)]), -25)
        with self.assertRaises(LoyaltyError):
            a.refund(D(2024, 1, 3), "B", [("grocery", 1)])
        with self.assertRaises(LoyaltyError):
            a.refund(D(2024, 1, 3), "B", [("dining", 100)])
        with self.assertRaises(LoyaltyError):
            a.refund(D(2024, 1, 3), "Z", [("grocery", 100)])
        self.assertEqual(a.qualifying_spend(D(2024, 1, 3)), 60400)
        self.assertEqual(a.qualifying_spend(D(2024, 1, 2)), 62400)
        self.assertEqual(a.balance(D(2024, 1, 3)), 610)

    def test_refund_shortfall_forgiven(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 1), [("electronics", 60000)], "A")
        a.redeem(D(2024, 1, 2), 600)
        self.assertEqual(a.refund(D(2024, 1, 3), "A", [("electronics", 60000)]), -600)
        self.assertEqual(a.balance(D(2024, 1, 3)), 0)
        self.assertEqual(a.purchase(D(2024, 1, 4), [("grocery", 1000)], "B"), 10)
        self.assertEqual(a.balance(D(2024, 1, 4)), 10)

    def test_redeem_validation_is_atomic(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 1), [("electronics", 70000)], "A")
        for bad in (400, 550, 0, -500):
            with self.assertRaises(LoyaltyError):
                a.redeem(D(2024, 1, 2), bad)
        with self.assertRaises(InsufficientPoints):
            a.redeem(D(2024, 1, 2), 800)
        self.assertTrue(issubclass(InsufficientPoints, LoyaltyError))
        self.assertEqual(a.balance(D(2024, 1, 2)), 700)
        self.assertEqual(a.redeem(D(2024, 1, 2), 700), "R1")
        a.award_bonus(D(2024, 1, 3), 500, 5)
        self.assertEqual(a.redeem(D(2024, 1, 3), 500), "R2")

    def test_date_order(self):
        a = Account("M1")
        a.purchase(D(2024, 5, 1), [("grocery", 100)], "A")
        with self.assertRaises(LoyaltyError):
            a.purchase(D(2024, 4, 30), [("grocery", 100)], "B")
        with self.assertRaises(LoyaltyError):
            a.expiring(D(2024, 4, 30))
        with self.assertRaises(LoyaltyError):
            a.award_bonus(D(2024, 4, 30), 5, 5)
        self.assertEqual(a.purchase(D(2024, 5, 1), [("grocery", 100)], "B"), 1)
        self.assertEqual(a.tier_on(D(2020, 1, 1)), "bronze")
        self.assertEqual(a.preview(D(2020, 1, 1), [("grocery", 100)]), 1)

    def test_bonus_validation(self):
        a = Account("M1")
        for pts, days in ((0, 5), (5, 0), (-1, 5), (5, -1)):
            with self.assertRaises(LoyaltyError):
                a.award_bonus(D(2024, 1, 1), pts, days)
        with self.assertRaises(LoyaltyError):
            a.expiring(D(2024, 1, 1), -1)

    def test_expiring_grouping(self):
        a = Account("M1")
        a.purchase(D(2024, 1, 5), [("grocery", 10000)], "A")    # 100 -> 2025-01-31
        a.purchase(D(2024, 1, 25), [("grocery", 20000)], "B")   # 200 -> 2025-01-31
        a.purchase(D(2024, 2, 1), [("grocery", 40000)], "C")    # 400 -> 2025-02-28
        a.award_bonus(D(2024, 12, 20), 50, 15)                   # -> 2025-01-03
        self.assertEqual(a.expiring(D(2025, 1, 1)), [(D(2025, 1, 3), 50), (D(2025, 1, 31), 300)])
        self.assertEqual(a.expiring(D(2025, 1, 1), 58), [(D(2025, 1, 3), 50), (D(2025, 1, 31), 300),
                                                          (D(2025, 2, 28), 400)])


class StatementRegression(unittest.TestCase):
    def test_format_gold_with_expiring(self):
        a = Account("M-9")
        a.purchase(D(2024, 1, 5), [("electronics", 160000)], "A")  # 1600 -> 2025-01-31
        a.award_bonus(D(2025, 1, 1), 50, 3)                         # -> 2025-01-03
        text = format_statement(statement(a, D(2025, 1, 2)))
        self.assertEqual(text, "\n".join([
            "Member M-9 - 2025-01-02",
            "Tier: gold (1600.00 qualifying)",
            "Top tier reached",
            "Points: 1650",
            "  50 expire on 2025-01-03",
            "  1600 expire on 2025-01-31",
        ]))

    def test_readme_example(self):
        a = Account("M-001")
        a.purchase(D(2024, 3, 2), [("grocery", 4250), ("fuel", 3000)], "T1")
        self.assertEqual(format_statement(statement(a, D(2024, 3, 2))), "\n".join([
            "Member M-001 - 2024-03-02",
            "Tier: bronze (72.50 qualifying)",
            "Spend 427.50 more for silver",
            "Points: 103",
        ]))
