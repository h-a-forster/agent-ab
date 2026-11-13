import unittest

from matchbook import run


class EngineTest(unittest.TestCase):
    def test_rest_and_trade(self):
        out = run([
            ("limit", "a1", "alice", "S", 101, 5),
            ("limit", "b1", "bob", "B", 102, 3),
        ])
        self.assertEqual(out["records"], [("rest", "a1", 5), ("trade", "b1", "a1", 101, 3)])
        self.assertEqual(out["asks"], [(101, 2, 1)])
        self.assertEqual(out["bids"], [])

    def test_price_then_time(self):
        out = run([
            ("limit", 1, "a", "B", 100, 1),
            ("limit", 2, "b", "B", 101, 1),
            ("limit", 3, "c", "B", 101, 1),
            ("market", 4, "d", "S", 2),
        ])
        trades = [r for r in out["records"] if r[0] == "trade"]
        self.assertEqual(trades, [("trade", 2, 4, 101, 1), ("trade", 3, 4, 101, 1)])
        self.assertEqual(out["bids"], [(100, 1, 1)])

    def test_cancel_unknown(self):
        self.assertEqual(run([("cancel", "x")])["records"], [("reject", "x")])


if __name__ == "__main__":
    unittest.main()
