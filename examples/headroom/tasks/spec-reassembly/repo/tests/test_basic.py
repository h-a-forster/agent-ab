import unittest

from reassembly import Reassembler


class Basic(unittest.TestCase):
    def test_two_fragments(self):
        r = Reassembler(timeout=10, max_bytes=100)
        self.assertIsNone(r.receive(0, "a", 3, b"def", False))
        self.assertEqual(r.pending(), ["a"])
        self.assertEqual(r.receive(1, "a", 0, b"abc", True), b"abcdef")
        self.assertEqual(r.pending(), [])


if __name__ == "__main__":
    unittest.main()
