import unittest

from framecodec import Decoder, FrameError, encode, rle_decode, rle_encode


def fletcher(data):
    s1 = s2 = 0
    for b in data:
        s1 = (s1 + b) % 255
        s2 = (s2 + s1) % 255
    return bytes([s2, s1])


def mk(flags, *parts, good=True):
    """Raw frame: A5, flags, the given byte parts verbatim, checksum."""
    covered = bytes([flags]) + b"".join(parts)
    cs = fletcher(covered)
    if not good:
        cs = bytes([cs[0] ^ 0xFF, cs[1]])
    return b"\xa5" + covered + cs


def frames(stream):
    """Split a stream of valid frames (as produced by encode)."""
    out, i = [], 0
    while i < len(stream):
        j = i + 2
        if stream[i + 1] & 4:
            while stream[j] & 0x80:
                j += 1
            j += 1
        n, shift = 0, 0
        while True:
            b = stream[j]
            n |= (b & 0x7F) << shift
            shift += 7
            j += 1
            if not b & 0x80:
                break
        end = j + n + 2
        out.append(stream[i:end])
        i = end
    return out


class Rle(unittest.TestCase):
    def test_encode_basic(self):
        self.assertEqual(rle_encode(b""), b"")
        self.assertEqual(rle_encode(b"aaa"), bytes.fromhex("80 61"))
        self.assertEqual(rle_encode(b"ab"), bytes.fromhex("01 61 62"))
        self.assertEqual(rle_encode(b"aab"), bytes.fromhex("02 61 61 62"))
        self.assertEqual(rle_encode(b"abbbc"), bytes.fromhex("00 61 80 62 00 63"))
        self.assertEqual(rle_encode(b"aabbbbaa"), bytes.fromhex("01 61 61 81 62 01 61 61"))

    def test_encode_run_cap(self):
        self.assertEqual(rle_encode(b"x" * 130), bytes.fromhex("FF 78"))
        self.assertEqual(rle_encode(b"x" * 131), bytes.fromhex("FF 78 00 78"))
        self.assertEqual(rle_encode(b"x" * 132), bytes.fromhex("FF 78 01 78 78"))
        self.assertEqual(rle_encode(b"x" * 133), bytes.fromhex("FF 78 80 78"))
        self.assertEqual(rle_encode(b"x" * 263), bytes.fromhex("FF 78 FF 78 80 78"))

    def test_encode_literal_cap(self):
        self.assertEqual(rle_encode(bytes(range(128))), b"\x7f" + bytes(range(128)))
        self.assertEqual(rle_encode(bytes(range(129))), b"\x7f" + bytes(range(128)) + b"\x00\x80")
        data = bytes(range(128)) + b"\x05\x05"
        self.assertEqual(rle_encode(data), b"\x7f" + bytes(range(128)) + b"\x01\x05\x05")
        data = bytes(range(127)) + b"\x09\x09\x09"
        self.assertEqual(rle_encode(data), b"\x7e" + bytes(range(127)) + b"\x80\x09")

    def test_decode(self):
        self.assertEqual(rle_decode(b""), b"")
        self.assertEqual(rle_decode(bytes.fromhex("80 61 01 62 63 FF 00")), b"aaabc" + b"\x00" * 130)
        for bad in ["02 61", "80", "00", "01 61 62 80"]:
            with self.subTest(bad=bad), self.assertRaises(FrameError):
                rle_decode(bytes.fromhex(bad))

    def test_roundtrip(self):
        import random
        rng = random.Random(7)
        for _ in range(200):
            n = rng.randrange(0, 600)
            data = bytes(rng.choice(b"ab\x00") if rng.random() < 0.7 else rng.randrange(256)
                         for _ in range(n))
            self.assertEqual(rle_decode(rle_encode(data)), data)


class Encoder(unittest.TestCase):
    def test_example(self):
        self.assertEqual(encode(0, b"hi"), bytes.fromhex("A5 11 02 68 69 84 E4"))

    def test_empty(self):
        self.assertEqual(encode(0, b""), bytes.fromhex("A5 11 00 22 11"))

    def test_channel(self):
        self.assertEqual(encode(300, b"z"), mk(0x15, b"\xac\x02", b"\x01", b"z"))
        self.assertEqual(encode(2**32 - 1, b""), mk(0x15, bytes.fromhex("FF FF FF FF 0F"), b"\x00"))

    def test_fragments(self):
        out = encode(0, b"abcde", max_payload=2)
        self.assertEqual(out, mk(0x10, b"\x02", b"ab") + mk(0x10, b"\x02", b"cd") + mk(0x11, b"\x01", b"e"))
        self.assertEqual(encode(0, b"abcd", max_payload=2),
                         mk(0x10, b"\x02", b"ab") + mk(0x11, b"\x02", b"cd"))

    def test_compressed(self):
        self.assertEqual(encode(5, b"aaaa", compress=True), mk(0x17, b"\x05", b"\x02", b"\x81\x61"))
        out = encode(0, b"aaaa", compress=True, max_payload=1)
        self.assertEqual(out, mk(0x12, b"\x01", b"\x81") + mk(0x13, b"\x01", b"\x61"))

    def test_long_length_varint(self):
        out = encode(0, b"q" * 200)
        self.assertEqual(out[:4], bytes.fromhex("A5 11 C8 01"))
        self.assertEqual(len(out), 4 + 200 + 2)

    def test_bad_args(self):
        for kw in [dict(channel=-1), dict(channel=2**32), dict(channel=True),
                   dict(max_payload=0), dict(max_payload=65536), dict(max_payload=True)]:
            args = dict(channel=0, max_payload=10)
            args.update(kw)
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                encode(args["channel"], b"x", max_payload=args["max_payload"])


class Decoding(unittest.TestCase):
    def test_bytewise_interleaved(self):
        a = frames(encode(1, b"first message", max_payload=4))
        b = frames(encode(2, b"second", max_payload=4, compress=True))
        c = frames(encode(0, b""))
        stream = a[0] + b[0] + a[1] + c[0] + b[1] + a[2] + a[3]
        d = Decoder()
        got = []
        for byte in stream:
            got += d.feed(bytes([byte]))
        self.assertEqual(got, [(0, b""), (2, b"second"), (1, b"first message")])
        d.finish()

    def test_many_in_one_feed(self):
        d = Decoder()
        s = encode(3, b"x") + encode(0, b"y" * 70000) + encode(3, b"z")
        self.assertEqual(d.feed(s), [(3, b"x"), (0, b"y" * 70000), (3, b"z")])
        self.assertIsNone(d.finish())

    def test_compressed_token_split_across_frames(self):
        data = b"ab" + b"c" * 50 + bytes(range(40))
        d = Decoder()
        self.assertEqual(d.feed(encode(9, data, compress=True, max_payload=1)), [(9, data)])

    def test_garbage_skipped(self):
        d = Decoder()
        self.assertEqual(d.feed(b"xyz" + encode(0, b"m") + b"\x00\x01"), [(0, b"m")])
        self.assertEqual(d.skipped, 5)
        d.finish()

    def test_bad_checksum_dropped(self):
        d = Decoder()
        s = mk(0x11, b"\x01", b"q", good=False) + encode(0, b"ok")
        self.assertEqual(d.feed(s), [(0, b"ok")])
        self.assertEqual((d.bad_frames, d.skipped), (1, 0))

    def test_bad_checksum_skips_validation(self):
        d = Decoder()
        s = mk(0x29, b"\x80\x00", good=False) + mk(0x15, b"\x00", b"\x00", good=False)
        self.assertEqual(d.feed(s + encode(4, b"k")), [(4, b"k")])
        self.assertEqual(d.bad_frames, 2)

    def test_bad_fragment_dropped_from_message(self):
        d = Decoder()
        s = mk(0x10, b"\x02", b"ab") + mk(0x10, b"\x02", b"cd", good=False) + mk(0x11, b"\x01", b"e")
        self.assertEqual(d.feed(s), [(0, b"abe")])

    def test_minimal_forms_accepted(self):
        d = Decoder()
        s = mk(0x15, bytes.fromhex("FF FF FF FF 0F"), b"\x00") + mk(0x11, b"\x00")
        self.assertEqual(d.feed(s), [(2**32 - 1, b""), (0, b"")])


class Errors(unittest.TestCase):
    def raises(self, *chunks):
        d = Decoder()
        with self.assertRaises(FrameError):
            for c in chunks:
                d.feed(c)
        return d

    def test_invalid_frames(self):
        cases = {
            "version": mk(0x21, b"\x00"),
            "version0": mk(0x01, b"\x00"),
            "reserved": mk(0x19, b"\x00"),
            "length not minimal": mk(0x11, b"\x81\x00", b"x"),
            "zero length not minimal": mk(0x11, b"\x80\x00"),
            "channel not minimal": mk(0x15, b"\x85\x00", b"\x00"),
            "explicit channel 0": mk(0x15, b"\x00", b"\x00"),
            "channel too big": mk(0x15, bytes.fromhex("80 80 80 80 10"), b"\x00"),
        }
        for name, frame in cases.items():
            with self.subTest(name):
                self.raises(frame)

    def test_immediate_errors(self):
        self.raises(bytes.fromhex("A5 14 80 80 80 80 80"))
        self.raises(bytes.fromhex("A5 10 80 80 04"))

    def test_mixed_compression(self):
        self.raises(mk(0x10, b"\x01", b"a") + mk(0x13, b"\x02", b"\x80\x61"))

    def test_mixed_compression_other_channel_ok(self):
        d = Decoder()
        s = mk(0x10, b"\x01", b"a") + mk(0x17, b"\x01", b"\x02", b"\x80\x61") + mk(0x11, b"\x01", b"b")
        self.assertEqual(d.feed(s), [(1, b"aaa"), (0, b"ab")])

    def test_rle_error_in_message(self):
        self.raises(mk(0x13, b"\x02", b"\x05\x61"))

    def test_broken_after_error(self):
        d = self.raises(mk(0x21, b"\x00"))
        with self.assertRaises(FrameError):
            d.feed(encode(0, b"x"))
        with self.assertRaises(FrameError):
            d.finish()

    def test_finish(self):
        d = Decoder()
        d.feed(encode(0, b"abc")[:-1])
        with self.assertRaises(FrameError):
            d.finish()
        d = Decoder()
        d.feed(b"\xa5")
        with self.assertRaises(FrameError):
            d.finish()
        d = Decoder()
        d.feed(frames(encode(2, b"abcdef", max_payload=3))[0])
        with self.assertRaises(FrameError):
            d.finish()
        d = Decoder()
        d.feed(encode(2, b"abc") + b"junk")
        self.assertIsNone(d.finish())


if __name__ == "__main__":
    unittest.main()
