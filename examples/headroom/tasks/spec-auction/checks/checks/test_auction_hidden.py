import unittest
from decimal import Decimal as D

from auction import AuctionError, Result, clear


class Clearing(unittest.TestCase):
    def test_full_levels_then_rationing(self):
        r = clear("a 4@9\nb 8@7\nc 3@7\n", 10)
        self.assertIsInstance(r, Result)
        self.assertEqual(r.allocations, [("a", 4), ("b", 4), ("c", 2)])
        self.assertEqual(r.clearing_price, D("7"))
        self.assertEqual(r.unsold, 0)
        self.assertEqual(r.payments, {"a": D(28), "b": D(28), "c": D(14)})

    def test_largest_remainder(self):
        r = clear("a 6@5\nb 4@5\nc 5@5\n", 10)
        self.assertEqual(r.allocations, [("a", 4), ("b", 3), ("c", 3)])

    def test_remainder_tie_earlier_submission(self):
        self.assertEqual(clear("zed 1@5\namy 1@5\n", 1).allocations, [("zed", 1)])
        self.assertEqual(clear("zed 1@5\namy 1@5\nbo 1@5\n", 2).allocations,
                         [("amy", 1), ("zed", 1)])
        r = clear("p 3@5\nq 3@5\nr 3@5\ns 3@5\n", 6)  # 1.5 each -> 1 each + 2 leftovers
        self.assertEqual(r.allocations, [("p", 2), ("q", 2), ("r", 1), ("s", 1)])

    def test_min_takes_bid_out_and_reshares(self):
        r = clear("a 8@5\nb 4@5 min=4\nc 3@5\n", 10)
        self.assertEqual(r.allocations, [("a", 7), ("c", 3)])
        self.assertEqual(r.unsold, 0)
        r = clear("a 8@5\nb 4@5 min=3\nc 3@5\n", 10)
        self.assertEqual(r.allocations, [("a", 5), ("b", 3), ("c", 2)])

    def test_all_offenders_removed_together(self):
        r = clear("a 12@5\nb 6@5 min=5\nc 6@5 min=5\nd 3@4\n", 14)
        self.assertEqual(r.allocations, [("a", 12), ("d", 2)])
        self.assertEqual(r.clearing_price, D(4))
        self.assertEqual(r.payments, {"a": D(48), "d": D(8)})

    def test_leftover_continues_to_lower_level(self):
        r = clear("a 6@5\nb 6@5 min=6\nc 5@4\n", 10)
        self.assertEqual(r.allocations, [("a", 6), ("c", 4)])
        self.assertEqual(r.clearing_price, D(4))
        self.assertEqual(r.unsold, 0)

    def test_min_met_exactly_full(self):
        r = clear("a 5@5 min=5\nb 5@3 min=5\n", 7)
        self.assertEqual(r.allocations, [("a", 5)])
        self.assertEqual(r.unsold, 2)
        self.assertEqual(r.clearing_price, D(5))

    def test_reserve_inclusive(self):
        r = clear("a 2@5\nb 2@4.99\nc 2@5.00\n", 5, reserve="5")
        self.assertEqual(r.allocations, [("a", 2), ("c", 2)])
        self.assertEqual(r.unsold, 1)
        self.assertEqual(r.clearing_price, D(5))
        r = clear("a 2@5\n", 5, reserve="5.01")
        self.assertEqual((r.allocations, r.clearing_price, r.unsold, r.payments), ([], None, 5, {}))

    def test_aggregation_and_payments(self):
        r = clear("ann 2@9\nbob 3@8\nann 2@7.50\n", 10)
        self.assertEqual(r.allocations, [("ann", 4), ("bob", 3)])
        self.assertEqual(r.clearing_price, D("7.5"))
        self.assertEqual(r.payments, {"ann": D("30.0"), "bob": D("22.5")})
        self.assertEqual(r.unsold, 3)

    def test_exact_decimal(self):
        r = clear("a 3@0.01\nb 7@0.1\n", 100)
        self.assertEqual(r.payments, {"a": D("0.03"), "b": D("0.07")})

    def test_zero_units_and_no_bids(self):
        r = clear("a 3@5\n", 0)
        self.assertEqual((r.allocations, r.clearing_price, r.unsold, r.payments), ([], None, 0, {}))
        r = clear("# nothing\n\n", 4)
        self.assertEqual((r.allocations, r.clearing_price, r.unsold, r.payments), ([], None, 4, {}))

    def test_zero_share_bid_gets_nothing(self):
        r = clear("a 5@5\nb 5@5\nc 1@5\n", 3)
        self.assertEqual(r.allocations, [("a", 2), ("b", 1)])

    def test_format_tolerance(self):
        r = clear("# bids\r\n\r\n  ann\t007@07.25   min=2 \r\nbo 1@8\r\n", 3)
        self.assertEqual(r.allocations, [("ann", 2), ("bo", 1)])
        self.assertEqual(r.clearing_price, D("7.25"))


class Errors(unittest.TestCase):
    def test_bad_bids(self):
        bad = ["Ann 1@5", "ann 0@5", "ann 1@5 min=0", "ann 1@5 min=2", "ann 1@5 max=1",
               "ann 1@.5", "ann 1@5.", "ann 1@5.125", "ann 1@-1", "ann 1@1e3", "ann 1 @5",
               "ann 1@5@6", "ann", "ann 2@5\nann 1@5.00", "ann 1@5 min=1 x", "ann \u0661@5",
               "ann1 1@5", "ann 1@5 min=", "ann 1@5 Min=1", "ann 1@"]
        for text in bad:
            with self.subTest(text=text), self.assertRaises(AuctionError):
                clear(text, 5)

    def test_bad_args(self):
        for units, reserve in [(-1, "0"), (True, "0"), (1.0, "0"), (5, "abc"), (5, "-1"),
                               (5, ".5"), (5, "1.234")]:
            with self.subTest(units=units, reserve=reserve), self.assertRaises(AuctionError):
                clear("a 1@5", units, reserve)

    def test_same_bidder_different_prices_ok(self):
        self.assertEqual(clear("ann 2@5\nann 1@6\n", 9).allocations, [("ann", 3)])

    def test_error_type(self):
        self.assertTrue(issubclass(AuctionError, ValueError))


if __name__ == "__main__":
    unittest.main()
