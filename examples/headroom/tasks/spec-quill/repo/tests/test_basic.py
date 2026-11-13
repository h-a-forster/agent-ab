import unittest

from quill import run


class Basic(unittest.TestCase):
    def test_example(self):
        self.assertEqual(run(": sq dup * ; 3 sq . 1 2"), ([1, 2], ["9"]))


if __name__ == "__main__":
    unittest.main()
