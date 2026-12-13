import unittest

from reassembly import Reassembler, ReassemblyError


class Assembly(unittest.TestCase):
    def test_out_of_order_and_overlap(self):
        r = Reassembler(10, 100)
        self.assertIsNone(r.receive(0, "a", 4, b"efgh", False))
        self.assertIsNone(r.receive(0, "a", 1, b"bcde", True))
        self.assertIsNone(r.receive(1, "a", 1, b"bc", True))
        self.assertEqual(r.receive(2, "a", 0, b"abcdefgh", True), b"abcdefgh")
        self.assertEqual((r.pending(), r.poisoned, r.expired, r.evicted), ([], [], [], []))

    def test_interleaved_ids(self):
        r = Reassembler(10, 100)
        r.receive(0, "x", 0, b"12", True)
        r.receive(0, "y", 2, b"!", False)
        self.assertEqual(r.pending(), ["x", "y"])
        self.assertEqual(r.receive(1, "y", 0, b"hi", True), b"hi!")
        self.assertEqual(r.receive(1, "x", 2, b"3", False), b"123")

    def test_empty_fragments(self):
        r = Reassembler(10, 100)
        self.assertIsNone(r.receive(0, "a", 5, b"", True))
        self.assertEqual(r.pending(), [])
        self.assertEqual(r.receive(0, "z", 0, b"", False), b"")
        r.receive(0, "b", 0, b"xyz", True)
        self.assertEqual(r.receive(0, "b", 3, b"", False), b"xyz")

    def test_final_fragment_same_length_twice(self):
        r = Reassembler(10, 100)
        r.receive(0, "a", 2, b"cd", False)
        r.receive(0, "a", 3, b"d", False)
        self.assertEqual(r.receive(0, "a", 0, b"ab", True), b"abcd")

    def test_id_reused_after_completion(self):
        r = Reassembler(10, 100)
        self.assertEqual(r.receive(0, "a", 0, b"one", False), b"one")
        self.assertIsNone(r.receive(1, "a", 0, b"tw", True))
        self.assertEqual(r.receive(2, "a", 2, b"o", False), b"two")


class Poison(unittest.TestCase):
    def test_conflicting_bytes(self):
        r = Reassembler(5, 100)
        r.receive(2, "a", 0, b"abc", True)
        self.assertIsNone(r.receive(3, "a", 2, b"Xd", False))
        self.assertEqual(r.poisoned, ["a"])
        self.assertEqual(r.pending(), [])
        # blocked until creation tick 2 + timeout 5 = 7, exclusive
        self.assertIsNone(r.receive(6, "a", 0, b"z", False))
        self.assertEqual(r.pending(), [])
        self.assertEqual(r.receive(7, "a", 0, b"z", False), b"z")
        self.assertEqual(r.poisoned, ["a"])

    def test_second_final_disagrees(self):
        r = Reassembler(5, 100)
        r.receive(0, "a", 2, b"cd", False)
        r.receive(0, "a", 0, b"abcde", False)
        self.assertEqual(r.poisoned, ["a"])

    def test_bytes_beyond_length(self):
        r = Reassembler(5, 100)
        r.receive(0, "a", 0, b"ab", False)  # complete at once
        r.receive(0, "b", 0, b"a", False)
        self.assertEqual(r.poisoned, [])
        r.receive(0, "c", 1, b"b", False)
        r.receive(0, "c", 1, b"bc", True)
        self.assertEqual(r.poisoned, ["c"])
        r.receive(0, "d", 5, b"x", True)
        r.receive(0, "d", 0, b"ab", False)
        self.assertEqual(r.poisoned, ["c", "d"])

    def test_poison_checked_before_capacity(self):
        r = Reassembler(50, 10)
        r.receive(0, "a", 0, b"12345678", True)
        r.receive(1, "b", 0, b"ab", True)
        r.receive(2, "b", 1, b"Xcd", True)
        self.assertEqual((r.poisoned, r.evicted, r.pending()), (["b"], [], ["a"]))
        # b's bytes were released: 2 more bytes fit without eviction
        r.receive(3, "c", 0, b"xy", True)
        self.assertEqual((r.evicted, r.pending()), ([], ["a", "c"]))

    def test_blocked_fragment_does_not_create(self):
        r = Reassembler(5, 100)
        r.receive(0, "a", 0, b"a", True)
        r.receive(0, "a", 0, b"b", True)
        r.receive(1, "a", 0, b"c", True)
        self.assertEqual(r.pending(), [])
        self.assertEqual(r.poisoned, ["a"])


class Expiry(unittest.TestCase):
    def test_timer_from_creation(self):
        r = Reassembler(5, 100)
        r.receive(0, "a", 0, b"a", True)
        r.receive(3, "a", 1, b"b", True)
        r.receive(4, "a", 2, b"c", True)
        self.assertEqual(r.pending(), ["a"])
        self.assertIsNone(r.receive(5, "a", 3, b"d", False))
        self.assertEqual(r.expired, ["a"])
        self.assertEqual(r.pending(), ["a"])  # a new datagram, created at tick 5
        self.assertEqual(r.receive(9, "a", 0, b"abc", True), b"abcd")

    def test_advance_order_and_boundary(self):
        r = Reassembler(5, 100)
        r.receive(0, "b", 0, b"x", True)
        r.receive(1, "a", 0, b"x", True)
        r.receive(2, "c", 0, b"x", True)
        r.advance(4)
        self.assertEqual(r.expired, [])
        r.advance(6)
        self.assertEqual(r.expired, ["b", "a"])
        self.assertEqual(r.pending(), ["c"])
        r.advance(6)
        r.advance(7)
        self.assertEqual(r.expired, ["b", "a", "c"])

    def test_time_must_not_go_back(self):
        r = Reassembler(5, 100)
        r.receive(4, "a", 0, b"x", True)
        with self.assertRaises(ReassemblyError):
            r.advance(3)
        with self.assertRaises(ReassemblyError):
            r.receive(3, "b", 0, b"x", True)
        self.assertEqual(r.pending(), ["a"])
        r.advance(4)


class Capacity(unittest.TestCase):
    def test_evict_oldest_until_fits(self):
        r = Reassembler(100, 10)
        r.receive(0, "a", 0, b"aaaa", True)
        r.receive(1, "b", 0, b"bbb", True)
        r.receive(1, "c", 0, b"cc", True)
        r.receive(2, "d", 0, b"dddddd", True)
        self.assertEqual(r.evicted, ["a", "b"])
        self.assertEqual(r.pending(), ["c", "d"])

    def test_only_new_positions_count(self):
        r = Reassembler(100, 10)
        r.receive(0, "a", 0, b"aaaa", True)
        r.receive(1, "b", 0, b"bbbbbb", True)
        r.receive(2, "b", 0, b"bbbbbb", True)
        self.assertEqual(r.evicted, [])
        r.receive(3, "b", 4, b"bbb", True)
        self.assertEqual(r.evicted, ["a"])
        self.assertEqual(r.pending(), ["b"])

    def test_exact_fit(self):
        r = Reassembler(100, 10)
        r.receive(0, "a", 0, b"aaaa", True)
        r.receive(0, "b", 0, b"bbbbbb", True)
        self.assertEqual((r.evicted, r.pending()), ([], ["a", "b"]))

    def test_too_big_drops_fragment_and_new_datagram(self):
        r = Reassembler(100, 10)
        r.receive(0, "a", 0, b"aaa", True)
        r.receive(0, "b", 0, b"bbb", True)
        self.assertIsNone(r.receive(1, "c", 0, b"c" * 11, False))
        self.assertEqual(r.evicted, ["a", "b"])
        self.assertEqual(r.pending(), [])
        self.assertEqual((r.poisoned, r.expired), ([], []))

    def test_dropped_final_records_no_length(self):
        r = Reassembler(100, 10)
        r.receive(0, "a", 0, b"aaaaaa", True)
        self.assertIsNone(r.receive(1, "a", 6, b"bbbbb", False))
        self.assertEqual(r.pending(), ["a"])
        self.assertEqual(r.receive(2, "a", 6, b"xy", False), b"aaaaaaxy")
        self.assertEqual(r.poisoned, [])

    def test_complete_single_fragment_counts(self):
        r = Reassembler(100, 4)
        self.assertIsNone(r.receive(0, "a", 0, b"12345", False))
        self.assertEqual(r.receive(0, "a", 0, b"1234", False), b"1234")


class Validation(unittest.TestCase):
    def test_bad_args(self):
        for t, mb in [(0, 5), (5, 0), (True, 5), (5, 1.0)]:
            with self.subTest(t=t, mb=mb), self.assertRaises(ReassemblyError):
                Reassembler(t, mb)
        r = Reassembler(5, 100)
        for args in [(-1, "a", 0, b"x", True), (True, "a", 0, b"x", True), (0, "", 0, b"x", True),
                     (0, 7, 0, b"x", True), (0, "a", -1, b"x", True), (0, "a", False, b"x", True),
                     (0, "a", 0, bytearray(b"x"), True), (0, "a", 0, "x", True),
                     (0, "a", 0, b"x", 1)]:
            with self.subTest(args=args), self.assertRaises(ReassemblyError):
                r.receive(*args)
        self.assertEqual(r.pending(), [])
        with self.assertRaises(ReassemblyError):
            r.advance(-1)

    def test_error_type(self):
        self.assertTrue(issubclass(ReassemblyError, ValueError))


if __name__ == "__main__":
    unittest.main()
