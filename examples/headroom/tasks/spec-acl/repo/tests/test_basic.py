import unittest

from acl import Decision, Policy


class Basic(unittest.TestCase):
    def test_simple(self):
        p = Policy.parse("allow read /docs/** to *\n")
        self.assertEqual(p.check("ann", "read", "/docs/a"), Decision(True, 1))
        self.assertEqual(p.check("ann", "write", "/docs/a"), Decision(False, None))


if __name__ == "__main__":
    unittest.main()
