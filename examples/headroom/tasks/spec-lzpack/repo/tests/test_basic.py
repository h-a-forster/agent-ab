import unittest

from lzpack import compress, decompress


class Basic(unittest.TestCase):
    def test_example(self):
        blob = compress(b"abcabcabcx")
        self.assertEqual(blob, bytes.fromhex("4C5A4231 0000000A 02616263 5802 0078"))
        self.assertEqual(decompress(blob), b"abcabcabcx")


if __name__ == "__main__":
    unittest.main()
