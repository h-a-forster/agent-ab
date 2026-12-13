import unittest

from petal import LexError, ParseError, PetalRuntimeError, parse, run, tokenize

try:
    from petal import IndentError
except ImportError:  # reported by test_indent_error_class
    IndentError = None


def kinds(src):
    return [t.kind for t in tokenize(src)]


class Existing(unittest.TestCase):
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

    def test_closures_free_form_braces(self):
        src = (
            "fn counter() {\n"
            "  let n = 0\n"
            "\t\tfn step() { n = n + 1; return n }\n"
            "        return step\n"
            "}\n"
            "let c = counter()\n"
            "c(); c()\n"
            "print c()\n"
        )
        self.assertEqual(run(src), ["3"])

    def test_multiline_call(self):
        src = 'print len([1,\n   2,\n 3])\nprint "a" + "b"'
        self.assertEqual(run(src), ["3", "ab"])

    def test_errors(self):
        with self.assertRaises(LexError) as cm:
            run('print 1\nprint "oops\n')
        self.assertEqual(cm.exception.line, 2)
        with self.assertRaises(ParseError) as cm:
            run("let x = 1\nlet = 2\n")
        self.assertEqual(cm.exception.line, 2)
        with self.assertRaises(PetalRuntimeError):
            run("print y")

    def test_tokens(self):
        self.assertEqual(kinds("let x = (1 +\n 2)\n"),
                         ["let", "NAME", "=", "(", "INT", "+", "INT", ")", "NEWLINE", "EOF"])

    def test_else_after_brace_must_share_line(self):
        with self.assertRaises(ParseError):
            parse("if true {\n  print 1\n}\nelse {\n  print 2\n}\n")

    def test_braces_keep_newlines(self):
        self.assertEqual(kinds("if a {\n\n  b\n}\n"),
                         ["if", "NAME", "{", "NEWLINE", "NEWLINE", "NAME", "NEWLINE", "}",
                          "NEWLINE", "EOF"])


class IndentedPrograms(unittest.TestCase):
    def test_if_elif_else(self):
        src = (
            "fn size(n):\n"
            "    if n < 3:\n"
            '        return "small"\n'
            "    elif n < 10:\n"
            '        return "mid"\n'
            "    else:\n"
            '        return "big"\n'
            "print size(1)\nprint size(5)\nprint size(50)\n"
        )
        self.assertEqual(run(src), ["small", "mid", "big"])

    def test_nested_multi_dedent_and_eof(self):
        src = (
            "let i = 0\n"
            "while i < 3:\n"
            "  let j = 0\n"
            "  while j < 2:\n"
            "    if (i + j) % 2 == 0:\n"
            "      print str(i) + str(j)\n"
            "    j = j + 1\n"
            "  i = i + 1\n"
            "print \"end\"\n"
            "if true:\n"
            "  if true:\n"
            "    print \"deep\""
        )
        self.assertEqual(run(src), ["00", "11", "20", "end", "deep"])

    def test_statement_follows_dedent_directly(self):
        src = "if false:\n    print 1\nprint 2; print 3\nwhile false:\n  print 4\nprint 5\n"
        self.assertEqual(run(src), ["2", "3", "5"])

    def test_semicolons_inside_block(self):
        self.assertEqual(run("if true:\n    print 1; print 2\n    print 3\n"), ["1", "2", "3"])

    def test_scopes(self):
        src = "let x = 1\nif true:\n    let x = 2\n    print x\nprint x\n"
        self.assertEqual(run(src), ["2", "1"])
        with self.assertRaises(PetalRuntimeError):
            run("if true:\n    let y = 2\nprint y\n")

    def test_tabs(self):
        src = "fn f(x):\n\tif x:\n\t\treturn 1\n\treturn 0\nprint f(true)\nprint f(false)\n"
        self.assertEqual(run(src), ["1", "0"])

    def test_crlf(self):
        src = "if true:\r\n    print 1\r\n\r\n    print 2\r\nprint 3\r\n"
        self.assertEqual(run(src), ["1", "2", "3"])
        self.assertEqual(run(src.replace("\r\n", "\r")), ["1", "2", "3"])


class TokenStream(unittest.TestCase):
    def test_indent_dedent_placement(self):
        src = "if a:\n    b\n\n  # note\n        \nc\n"
        self.assertEqual(kinds(src), ["if", "NAME", ":", "NEWLINE", "INDENT", "NAME", "NEWLINE",
                                      "DEDENT", "NAME", "NEWLINE", "EOF"])

    def test_dedents_at_eof_without_newline(self):
        src = "while a:\n  if b:\n    c"
        self.assertEqual(kinds(src), ["while", "NAME", ":", "NEWLINE", "INDENT", "if", "NAME",
                                      ":", "NEWLINE", "INDENT", "NAME", "NEWLINE", "DEDENT",
                                      "DEDENT", "EOF"])

    def test_double_dedent_before_token(self):
        src = "if a:\n  if b:\n    c\nd\n"
        self.assertEqual(kinds(src)[-7:], ["NAME", "NEWLINE", "DEDENT", "DEDENT", "NAME", "NEWLINE",
                                           "EOF"])
        toks = [t for t in tokenize(src) if t.kind in ("INDENT", "DEDENT")]
        self.assertTrue(all(t.value is None for t in toks))

    def test_empty_and_comment_only(self):
        self.assertEqual(kinds(""), ["EOF"])
        self.assertEqual(kinds("\n   # hi\n\t\n"), ["EOF"])

    def test_comment_after_colon(self):
        self.assertEqual(kinds("else: # c\n  x\n")[:4], ["else", ":", "NEWLINE", "INDENT"])


class BlankAndComments(unittest.TestCase):
    def test_odd_blank_and_comment_lines_ignored(self):
        src = (
            "if true:\n"
            "    print 1\n"
            "# a comment at column one\n"
            "\t\n"
            "  \t  # comment with mixed whitespace\n"
            "\n"
            "    print 2\n"
            "print 3\n"
        )
        self.assertEqual(run(src), ["1", "2", "3"])

    def test_comment_lines_do_not_count_as_header_body(self):
        src = "while false:\n# c\n\n    print 1\nprint 2\n"
        self.assertEqual(run(src), ["2"])


class IndentErrors(unittest.TestCase):
    def assertIndentError(self, src, line):
        with self.assertRaises(LexError) as cm:
            tokenize(src)
        self.assertIsInstance(cm.exception, IndentError)
        self.assertEqual(cm.exception.line, line)

    def test_indent_error_class(self):
        self.assertIsNotNone(IndentError, "petal must export IndentError")
        self.assertTrue(issubclass(IndentError, LexError))

    def test_unexpected_indent(self):
        self.assertIndentError("let x = 1\n  print x\n", 2)
        self.assertIndentError("if a:\n  b\n  c\n    d\n", 4)

    def test_expected_indented_block(self):
        self.assertIndentError("if a:\nb\n", 2)
        self.assertIndentError("x = 1\nwhile a:\n\n  # only a comment\n", 2)
        self.assertIndentError("if a:\n  if b:\n  c\n", 3)

    def test_inconsistent_dedent(self):
        self.assertIndentError("if a:\n    b\n  c\n", 3)
        self.assertIndentError("if a:\n  if b:\n      c\n    d\n", 4)

    def test_mixed_tabs_and_spaces(self):
        self.assertIndentError("if a:\n \tb\n", 2)
        self.assertIndentError("if a:\n  b\nif c:\n\td\n", 4)
        self.assertIndentError("if a:\n\tb\n\tif c:\n\t\t\td\n\t  e\n", 5)

    def test_unmeasured_lines_exempt_from_tab_rule(self):
        src = "if true:\n    print [1,\n\t\t2][1]\n    print 3\n"
        self.assertEqual(run(src), ["2", "3"])

    def test_indent_error_beats_parse_error(self):
        self.assertIndentError("let = 1\nif a:\n  b\n c\n", 4)
        with self.assertRaises(IndentError):
            parse("let = 1\nif a:\n  b\n c\n")


class Continuations(unittest.TestCase):
    def test_brackets(self):
        src = (
            "fn add(a,\n"
            "        b):\n"
            "    return a + b\n"
            "if (add(1, 2) == 3 and\n"
            "  true):\n"
            "    let xs = [1,\n"
            "2,\n"
            "              3]\n"
            "    print len(xs)\n"
        )
        self.assertEqual(run(src), ["3"])

    def test_backslash(self):
        src = (
            "let x = 1 + \\\n"
            "        2\n"
            "if x == 3 and \\\n"
            "true:\n"
            "    print x \\\n"
            "+ 1\n"
            "print \"a\\\\b\"  # comment \\\n"
            "print 9\n"
        )
        self.assertEqual(run(src), ["4", "a\\b", "9"])
        self.assertEqual(kinds("a \\\n  b\n"), ["NAME", "NAME", "NEWLINE", "EOF"])

    def test_bad_backslash(self):
        for src, line in (("x = 1 \\ \n+ 2\n", 1), ("print 1\nx = 1 \\", 2),
                          ("print 1\nx = \\y\n", 2)):
            with self.subTest(src=src):
                with self.assertRaises(LexError) as cm:
                    tokenize(src)
                self.assertEqual(cm.exception.line, line)


class Syntax(unittest.TestCase):
    def test_text_after_colon(self):
        with self.assertRaises(ParseError) as cm:
            parse("if true: print 1\nprint 2\n")
        self.assertEqual(cm.exception.line, 1)

    def test_header_inside_braces(self):
        with self.assertRaises(ParseError):
            parse("while true {\n    if true:\n        print 1\n}\n")

    def test_mixed_forms(self):
        src = (
            "fn sign(n):\n"
            "    if n > 0 {\n"
            '  return "pos"\n'
            "    } elif n < 0:\n"
            '        return "neg"\n'
            "    else {\n"
            '                 return "zero"\n'
            "    }\n"
            "print sign(2)\nprint sign(-2)\nprint sign(0)\n"
            "if false {\n"
            "    print 1\n"
            "} else:\n"
            "  print 2\n"
            "while false { print 3 }\n"
            "print 4\n"
        )
        self.assertEqual(run(src), ["pos", "neg", "zero", "2", "4"])

    def test_indented_same_as_braces(self):
        braces = (
            "fn fib(n) {\n"
            "  if n < 2 { return n }\n"
            "  return fib(n - 1) + fib(n - 2)\n"
            "}\n"
            "let out = []\n"
            "let i = 0\n"
            "while i < 8 { push(out, fib(i)); i = i + 1 }\n"
            "print out\n"
        )
        indented = (
            "fn fib(n):\n"
            "  if n < 2:\n"
            "    return n\n"
            "  return fib(n - 1) + fib(n - 2)\n"
            "let out = []\n"
            "let i = 0\n"
            "while i < 8:\n"
            "  push(out, fib(i)); i = i + 1\n"
            "print out\n"
        )
        self.assertEqual(run(indented), run(braces))
        self.assertEqual(run(indented), ["[0, 1, 1, 2, 3, 5, 8, 13]"])


if __name__ == "__main__":
    unittest.main()
