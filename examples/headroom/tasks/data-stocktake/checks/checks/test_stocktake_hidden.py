import unittest
from datetime import date

from stocktake import Variance, reconcile

CAT = {"W1": (12, 10), "W2": (6, None), "W3": (None, None), "W4": (None, 5)}
AS_OF = date(2024, 6, 1)


def run(journal, counts="", as_of=AS_OF):
    return reconcile("\n".join(journal) + "\n", "\n".join(counts) + "\n", CAT, as_of)


class Issue(unittest.TestCase):
    BASE = ["2024-01-01 RCV A W1 10ea L2 2024-03-01",
            "2024-01-01 RCV A W1 10ea L1 2024-03-01",
            "2024-01-01 RCV A W1 5ea L0 2024-02-01"]

    def test_fefo_skips_expired_and_ties_by_lot(self):
        res = run(self.BASE + ["2024-02-10 ISS A W1 12ea"])
        self.assertEqual(res.errors, [])
        self.assertEqual(res.stock, {("A", "W1", "L2"): 8, ("A", "W1", "L0"): 5})

    def test_expiring_today_is_usable(self):
        res = run(self.BASE + ["2024-02-01 ISS A W1 1cs"])
        self.assertEqual(res.stock, {("A", "W1", "L1"): 3, ("A", "W1", "L2"): 10})

    def test_insufficient_counts_only_usable_stock(self):
        res = run(self.BASE + ["2024-02-10 ISS A W1 21ea", "2024-02-10 ISS A W1 20ea"])
        self.assertEqual(res.errors, [(4, "insufficient")])
        self.assertEqual(res.stock, {("A", "W1", "L0"): 5})

    def test_lot_ids_compare_as_strings(self):
        res = run(["2024-01-01 RCV A W1 5ea L9 2024-03-01",
                   "2024-01-01 RCV A W1 5ea L10 2024-03-01",
                   "2024-01-02 ISS A W1 6ea"])
        self.assertEqual(res.stock, {("A", "W1", "L9"): 4})

    def test_other_location_not_used(self):
        res = run(["2024-01-01 RCV A W1 5ea L1 2024-03-01",
                   "2024-01-01 RCV B W1 5ea L2 2024-03-01",
                   "2024-01-02 ISS A W1 6ea"])
        self.assertEqual(res.errors, [(3, "insufficient")])


class Move(unittest.TestCase):
    def test_move_includes_expired_and_keeps_lots(self):
        res = run(Issue.BASE + ["2024-02-10 ISS A W1 12ea", "2024-02-11 MOV A B-2 W1 7ea"],
                  as_of=date(2024, 3, 2))
        self.assertEqual(res.errors, [])
        self.assertEqual(res.stock, {("A", "W1", "L2"): 6, ("B-2", "W1", "L0"): 5, ("B-2", "W1", "L2"): 2})
        self.assertEqual(res.expired, [("B-2", "W1", "L0", date(2024, 2, 1), 5),
                                       ("A", "W1", "L2", date(2024, 3, 1), 6),
                                       ("B-2", "W1", "L2", date(2024, 3, 1), 2)])

    def test_move_insufficient_all_or_nothing(self):
        res = run(["2024-01-01 RCV A W1 5ea L1 2023-01-01", "2024-01-02 MOV A B W1 6ea",
                   "2024-01-03 MOV A B W1 5ea"])
        self.assertEqual(res.errors, [(2, "insufficient")])
        self.assertEqual(res.stock, {("B", "W1", "L1"): 5})


class Ordering(unittest.TestCase):
    def test_date_order_then_file_order(self):
        res = run(["2024-01-05 ISS A W2 1cs",
                   "2024-01-03 RCV A W2 1cs X 2025-01-01",
                   "2024-01-07 ISS A W2 3ea",
                   "2024-01-07 RCV A W2 3ea X 2025-01-01"])
        self.assertEqual(res.errors, [(3, "insufficient")])
        self.assertEqual(res.stock, {("A", "W2", "X"): 3})

    def test_expiry_fixed_by_first_receipt_in_processing_order(self):
        res = run(["2024-02-01 RCV A W1 1ea Q 2025-01-01",
                   "2024-01-01 RCV A W1 1ea Q 2026-01-01",
                   "2024-03-01 RCV B W1 1ea Q 2026-01-01",
                   "2024-03-01 RCV B W2 1ea Q 2027-01-01"])
        self.assertEqual(res.errors, [(1, "lot-mismatch")])
        self.assertEqual(res.stock, {("A", "W1", "Q"): 1, ("B", "W1", "Q"): 1, ("B", "W2", "Q"): 1})

    def test_failed_receipt_does_not_fix_expiry(self):
        res = run(["2024-01-01 RCV A W3 1cs Z 2025-01-01",
                   "2024-01-02 RCV A W3 2ea Z 2025-06-01"])
        self.assertEqual(res.errors, [(1, "unit")])
        self.assertEqual(res.stock, {("A", "W3", "Z"): 2})


class Units(unittest.TestCase):
    def test_conversions_and_unit_errors(self):
        res = run(["2024-01-01 RCV A W1 1pl P 2025-01-01",
                   "2024-01-01 RCV A W2 2cs P 2025-01-01",
                   "2024-01-01 RCV A W2 1pl P 2025-01-01",
                   "2024-01-01 RCV A W3 1cs P 2025-01-01",
                   "2024-01-01 RCV A W4 1pl P 2025-01-01",
                   "2024-01-01 RCV A W4 1cs P 2025-01-01",
                   "2024-01-01 RCV A W4 7ea P 2025-01-01",
                   "2024-01-02 ISS A W1 1cs",
                   "2024-01-02 ADJ A W1 -1pl P"])
        self.assertEqual(res.errors, [(3, "unit"), (4, "unit"), (5, "unit"), (6, "unit"), (9, "insufficient")])
        self.assertEqual(res.stock, {("A", "W1", "P"): 108, ("A", "W2", "P"): 12, ("A", "W4", "P"): 7})


class Adjust(unittest.TestCase):
    def test_adjustments(self):
        res = run(["2024-01-01 RCV A W1 5ea L1 2025-01-01",
                   "2024-01-02 ADJ A W1 -6ea L1",
                   "2024-01-02 ADJ B W1 -1ea L1",
                   "2024-01-02 ADJ B W1 +2ea L1",
                   "2024-01-02 ADJ A W1 +1ea L7",
                   "2024-01-02 ADJ A W1 -7ea L7",
                   "2024-01-03 ADJ A W1 -5ea L1",
                   "2024-01-03 ADJ A W2 +1ea L1"])
        self.assertEqual(res.errors, [(2, "insufficient"), (3, "insufficient"), (5, "unknown-lot"),
                                      (6, "insufficient"), (8, "unknown-lot")])
        self.assertEqual(res.stock, {("B", "W1", "L1"): 2})
        self.assertEqual(res.expired, [])

    def test_adjusted_lot_keeps_expiry_for_issue(self):
        res = run(["2024-01-01 RCV A W1 5ea OLD 2024-01-10",
                   "2024-01-01 RCV A W1 5ea NEW 2024-12-31",
                   "2024-01-20 ADJ C W1 +3ea OLD",
                   "2024-01-20 ADJ C W1 +3ea NEW",
                   "2024-01-21 ISS C W1 4ea"])
        self.assertEqual(res.errors, [(5, "insufficient")])
        res = run(["2024-01-01 RCV A W1 5ea OLD 2024-01-10",
                   "2024-01-01 RCV A W1 5ea NEW 2024-12-31",
                   "2024-01-20 ADJ C W1 +3ea OLD",
                   "2024-01-20 ADJ C W1 +3ea NEW",
                   "2024-01-21 ISS C W1 2ea"])
        self.assertEqual(res.stock[("C", "W1", "NEW")], 1)
        self.assertEqual(res.stock[("C", "W1", "OLD")], 3)


class Syntax(unittest.TestCase):
    def test_journal_errors(self):
        lines = [
            "# header comment",
            "",
            "2024-01-01 RCV A W1 1ea L1 2025-01-01   # trailing comment",
            "2024-01-01 RCV A W1 0ea L1 2025-01-01",
            "2024-01-01 RCV A ZZ 1ea L1 2025-01-01",
            "2024-01-01 RCV A ZZ 1pl L1 2025-01-01",
            "2024-01-01 RCV A ZZ 0ea L1 2025-01-01",
            "2024-01-01 rcv A W1 1ea L1 2025-01-01",
            "2024-01-01 RCV a W1 1ea L1 2025-01-01",
            "2024-01-01 RCV A W1 1ea L1 2025-02-30",
            "2024-1-01 RCV A W1 1ea L1 2025-01-01",
            "2024-01-01 RCV A W1 1EA L1 2025-01-01",
            "2024-01-01 RCV A W1 1 ea L1 2025-01-01",
            "2024-01-01 RCV A W1 1ea L-1 2025-01-01",
            "2024-01-01 RCV A W1 1ea L1",
            "2024-01-01 ISS A W1 1ea extra",
            "2024-01-01 ISS A W1 +1ea",
            "2024-01-01 ADJ A W1 1ea L1",
            "2024-01-01 MOV A A W1 1ea",
            "2024-01-01 XFR A B W1 1ea",
            "2024-01-01",
            "   \t  ",
            "2024-01-01\tRCV  A\tW1 2ea   L1 2025-01-01",
            "2024-01-01 RCV A w1 1ea L1 2025-01-01",
        ]
        res = run(lines)
        self.assertEqual(res.errors, [(4, "syntax"), (5, "unknown-sku"), (6, "unknown-sku"), (7, "syntax"),
                                      (8, "syntax"), (9, "syntax"), (10, "syntax"), (11, "syntax"),
                                      (12, "syntax"), (13, "syntax"), (14, "syntax"), (15, "syntax"),
                                      (16, "syntax"), (17, "syntax"), (18, "syntax"), (19, "syntax"),
                                      (20, "syntax"), (21, "syntax"), (24, "syntax")])
        self.assertEqual(res.stock, {("A", "W1", "L1"): 3})

    def test_crlf(self):
        res = reconcile("2024-01-01 RCV A W1 1ea L1 2025-01-01\r\n2024-01-01 ISS A W1 2ea\r\n",
                        "A W1 1ea\r\n", CAT, AS_OF)
        self.assertEqual(res.errors, [(2, "insufficient")])
        self.assertEqual(res.variances, [Variance("A", "W1", 1, 1, 0)])


class Counts(unittest.TestCase):
    def test_variances(self):
        journal = ["2024-01-01 RCV A1 W1 2cs L1 2025-01-01",
                   "2024-01-01 RCV A1 W1 1cs L2 2023-01-01",
                   "2024-01-01 RCV A-2 W2 1cs L1 2025-01-01",
                   "2024-01-01 RCV C W2 1ea L1 2025-01-01",
                   "2024-01-02 ISS C W2 1ea"]
        counts = ["A1 W1 2cs 5ea   # two full cases",
                  "A1 W1 1ea",
                  "B W1 0ea",
                  "D W2 1cs",
                  "A1 W9 1ea",
                  "A1 W2 1pl",
                  "A1 W1",
                  "A1 W1 1ea 2",
                  "a1 W1 1ea",
                  "",
                  "A1 W1 0cs 1pl"]
        res = run(journal, counts)
        self.assertEqual(res.count_errors, [(5, "unknown-sku"), (6, "unit"), (7, "syntax"), (8, "syntax"),
                                            (9, "syntax")])
        self.assertEqual(res.variances, [
            Variance("A-2", "W2", 6, None, None),
            Variance("A1", "W1", 36, 150, 114),
            Variance("B", "W1", 0, 0, 0),
            Variance("D", "W2", 0, 6, 6),
        ])

    def test_expired_report(self):
        res = run(["2024-01-01 RCV Z W1 1ea A 2024-05-31",
                   "2024-01-01 RCV B W1 2ea B 2024-05-31",
                   "2024-01-01 RCV B W1 3ea C 2024-06-01",
                   "2024-01-01 RCV A W2 4ea D 2024-05-31",
                   "2024-01-01 RCV A W1 5ea E 2024-01-15",
                   "2024-01-01 RCV A W1 6ea A 2024-05-31",
                   "2024-01-01 RCV A W1 6ea F 2024-05-30"])
        self.assertEqual(res.expired, [
            ("A", "W1", "E", date(2024, 1, 15), 5),
            ("A", "W1", "F", date(2024, 5, 30), 6),
            ("A", "W1", "A", date(2024, 5, 31), 6),
            ("A", "W2", "D", date(2024, 5, 31), 4),
            ("B", "W1", "B", date(2024, 5, 31), 2),
            ("Z", "W1", "A", date(2024, 5, 31), 1),
        ])


if __name__ == "__main__":
    unittest.main()
