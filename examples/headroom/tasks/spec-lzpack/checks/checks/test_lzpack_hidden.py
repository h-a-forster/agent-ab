import random
import unittest

from lzpack import LzError, compress, decompress


def hx(s):
    return bytes.fromhex(s)


def head(n):
    return b"LZB1" + n.to_bytes(4, "big")


def no_triples(n):
    """n bytes in which no 3-byte sequence occurs twice."""
    out = bytearray()
    for a in range(60):
        for b in range(60):
            out += bytes([a, 100 + b])
    assert len(out) >= n
    return bytes(out[:n])


class Compress(unittest.TestCase):
    def test_example(self):
        self.assertEqual(compress(b"abcabcabcx"), hx("4C5A4231 0000000A 02616263 5802 0078"))

    def test_empty(self):
        self.assertEqual(compress(b""), head(0))

    def test_overlapping_run(self):
        self.assertEqual(compress(b"aaaaaaa"), head(7) + hx("0061 5800"))

    def test_lazy_defers_for_longer_match(self):
        self.assertEqual(compress(b"abcQbcdeabcde"),
                         head(13) + hx("08 61626351 62636465 61") + hx("48 04"))

    def test_lazy_equal_length_does_not_defer(self):
        # at 6: "abc" (d=6), at 7: "bcd"... only length 3 as well -> take the match at 6
        data = b"abcbcdabcd"
        # i=6: L=3 d=6; i=7: "bcd" matches at 3 (d=4) with L=3 -> not longer
        self.assertEqual(compress(data), head(10) + hx("05 616263626364") + hx("40 05") + hx("00 64"))

    def test_smallest_distance_on_ties(self):
        self.assertEqual(compress(b"abcXabcYabcZ"),
                         head(12) + hx("03 61626358 4003 0059 4003 005A"))

    def test_long_matches_and_length_cap(self):
        self.assertEqual(compress(b"q" * 200), head(200) + hx("0071 FF0000 C20000"))

    def test_short_long_by_length(self):
        self.assertEqual(compress(b"0123" + b"0123012301"), head(14) + hx("03 30313233 7803"))
        self.assertEqual(compress(b"xyzw" * 4), head(16) + hx("03 78797A77 890003"))
        self.assertEqual(compress(b"xyzw" * 3), head(12) + hx("03 78797A77 6803"))

    def test_short_long_by_distance(self):
        blk = no_triples(2048)
        expect = head(2053) + b"".join(b"\x3f" + blk[k:k + 64] for k in range(0, 2048, 64))
        self.assertEqual(compress(blk + blk[:5]), expect + hx("57FF"))
        blk = no_triples(2049)
        expect = head(2054) + b"".join(b"\x3f" + blk[k:k + 64] for k in range(0, 2048, 64))
        expect += b"\x00" + blk[2048:]
        self.assertEqual(compress(blk + blk[:5]), expect + hx("820800"))

    def test_literal_flush(self):
        u = no_triples(65)
        self.assertEqual(compress(u[:64]), head(64) + b"\x3f" + u[:64])
        self.assertEqual(compress(u), head(65) + b"\x3f" + u[:64] + b"\x00" + u[64:])
        blk = no_triples(2500)
        out = compress(blk + blk[:10])
        tail = b"\x03" + blk[2496:2500] + hx("8709C3")
        self.assertTrue(out.endswith(tail))
        self.assertEqual(len(out), 8 + 39 * 65 + len(tail))

    def test_roundtrip(self):
        rng = random.Random(11)
        words = [b"alpha", b"beta", b"gamma", b" ", b"\n", b"delta", b"aa", b"zzzz"]
        for _ in range(40):
            data = b"".join(rng.choice(words) for _ in range(rng.randrange(0, 300)))
            self.assertEqual(decompress(compress(data)), data)
        for _ in range(20):
            data = bytes(rng.randrange(4) for _ in range(rng.randrange(0, 600)))
            self.assertEqual(decompress(compress(data)), data)


class Decompress(unittest.TestCase):
    def test_valid_streams(self):
        self.assertEqual(decompress(head(0)), b"")
        self.assertEqual(decompress(head(6) + hx("0061 5000")), b"aaaaaa")
        self.assertEqual(decompress(head(6) + hx("05 616263616263")), b"abcabc")
        self.assertEqual(decompress(head(6) + hx("02 616263 800002")), b"abcabc")
        self.assertEqual(decompress(head(5) + hx("016162 4001")), b"ababa")

    def test_errors(self):
        bad = [
            b"", b"LZB1", b"LZB1\x00\x00\x00", head(3)[:7],
            b"LZB2" + (3).to_bytes(4, "big") + hx("02616263"),
            head(3) + hx("026162"), head(3) + hx("0061 40"), head(4) + hx("0061 8000"),
            head(5) + hx("0061 4001"), head(2) + hx("02616263"), head(5) + hx("0061"),
            head(3) + hx("0061 4000"), head(1) + hx("0061 4000"), head(0) + hx("0061"),
        ]
        for blob in bad:
            with self.subTest(blob=blob.hex()), self.assertRaises(LzError):
                decompress(blob)

    def test_not_bytes(self):
        for blob in [bytearray(head(0)), head(0).decode()]:
            with self.assertRaises(LzError):
                decompress(blob)

    def test_error_type(self):
        self.assertTrue(issubclass(LzError, ValueError))


if __name__ == "__main__":
    unittest.main()
