import unittest

from framecodec import Decoder, encode


class Basic(unittest.TestCase):
    def test_example(self):
        self.assertEqual(encode(0, b"hi"), bytes.fromhex("A5 11 02 68 69 84 E4"))

    def test_roundtrip(self):
        d = Decoder()
        self.assertEqual(d.feed(encode(7, b"hello")), [(7, b"hello")])
        d.finish()


if __name__ == "__main__":
    unittest.main()
