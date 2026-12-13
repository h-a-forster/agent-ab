import unittest

from roster import Shift, Worker, build


class Basic(unittest.TestCase):
    def test_one_shift(self):
        ws = [Worker("ann", frozenset({"till"}), 40, 5), Worker("bob", frozenset({"till"}), 40, 5)]
        r = build(ws, [Shift("mon-am", 0, 8, 16, "till", 1)])
        self.assertEqual(r.assignments, {"mon-am": ["ann"]})
        self.assertEqual(r.hours, {"ann": 8, "bob": 0})
        self.assertEqual(r.unfilled, [])


if __name__ == "__main__":
    unittest.main()
