import unittest

from petal import LexError, ParseError, PetalRuntimeError, run, tokenize


class Programs(unittest.TestCase):
    def test_loop_and_function(self):
        src = (
            "fn square(x) { return x * x }\n"
            "let i = 1\n"
            "while i <= 3 {\n"
            "    print square(i)\n"
            "    i = i + 1\n"
            "}\n"
        )
        self.assertEqual(run(src), ["1", "4", "9"])

    def test_if_chain(self):
        src = 'let n = 5\nif n < 3 { print "small" } elif n < 10 { print "mid" } else { print "big" }'
        self.assertEqual(run(src), ["mid"])

    def test_closures(self):
        src = (
            "fn counter() {\n"
            "  let n = 0\n"
            "  fn step() { n = n + 1; return n }\n"
            "  return step\n"
            "}\n"
            "let c = counter()\n"
            "c(); c()\n"
            "print c()\n"
        )
        self.assertEqual(run(src), ["3"])

    def test_multiline_call(self):
        src = 'print len([1,\n   2,\n 3])\nprint "a" + "b"'
        self.assertEqual(run(src), ["3", "ab"])


class Errors(unittest.TestCase):
    def test_lex_error_line(self):
        with self.assertRaises(LexError) as cm:
            run('print 1\nprint "oops\n')
        self.assertEqual(cm.exception.line, 2)

    def test_parse_error_line(self):
        with self.assertRaises(ParseError) as cm:
            run("let x = 1\nlet = 2\n")
        self.assertEqual(cm.exception.line, 2)

    def test_runtime_error(self):
        with self.assertRaises(PetalRuntimeError):
            run("print y")

    def test_tokens(self):
        kinds = [t.kind for t in tokenize("let x = (1 +\n 2)\n")]
        self.assertEqual(kinds, ["let", "NAME", "=", "(", "INT", "+", "INT", ")", "NEWLINE", "EOF"])


if __name__ == "__main__":
    unittest.main()
