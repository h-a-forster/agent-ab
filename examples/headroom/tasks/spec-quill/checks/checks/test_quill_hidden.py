import unittest

from quill import QuillError, run


def stack(src, **kw):
    return run(src, **kw)[0]


def out(src, **kw):
    return run(src, **kw)[1]


class Base(unittest.TestCase):
    def kind(self, src, kind, output=None, **kw):
        with self.assertRaises(QuillError) as cm:
            run(src, **kw)
        self.assertEqual(cm.exception.kind, kind, src)
        if output is not None:
            self.assertEqual(cm.exception.output, output, src)


class Arithmetic(Base):
    def test_truncating_division(self):
        self.assertEqual(stack("7 2 / -7 2 / 7 -2 / -7 -2 /"), [3, -3, -3, 3])
        self.assertEqual(stack("7 2 mod -7 2 mod 7 -2 mod -7 -2 mod"), [1, -1, 1, -1])
        self.assertEqual(stack("10 5 / 0 5 mod"), [2, 0])

    def test_div_zero(self):
        self.kind("1 0 /", "div0")
        self.kind("1 0 mod", "div0")

    def test_basic_ops(self):
        self.assertEqual(stack("2 3 + 2 3 - 2 3 *"), [5, -1, 6])
        self.assertEqual(stack("1 2 < 2 1 < 2 2 = 3 2 > 2 3 >"), [-1, 0, -1, -1, 0])
        self.assertEqual(stack("5 not 0 not 6 3 and -1 0x0F and 4 1 or"), [0, -1, 2, 15, 5])
        self.assertEqual(stack("99999999999 99999999999 *"), [99999999999 ** 2])

    def test_stack_words(self):
        self.assertEqual(stack("1 2 3 rot"), [2, 3, 1])
        self.assertEqual(stack("1 2 over"), [1, 2, 1])
        self.assertEqual(stack("1 2 swap 3 drop 4 dup"), [2, 1, 4, 4])
        self.assertEqual(stack("5 6 7 2 pick"), [5, 6, 7, 5])
        self.assertEqual(stack("1 0 pick"), [1, 1])
        self.kind("1 2 -1 pick", "range")
        self.kind("1 1 pick", "underflow")
        self.kind("pick", "underflow")

    def test_underflow(self):
        for src in ["+", "1 +", "drop", "rot", "1 2 rot", "if 1 then", "do loop", "1 do loop",
                    ".", "emit", "not", "begin until", "-"]:
            with self.subTest(src=src):
                self.kind(src, "underflow")


class Tokens(Base):
    def test_numbers(self):
        self.assertEqual(stack("0x1F -0x10 0XaB -0 007 -12"), [31, -16, 171, 0, 7, -12])
        for src in ["1a", "--1", "0x", "+1", "0x1G"]:
            with self.subTest(src=src):
                self.kind(src, "undefined")

    def test_comments(self):
        self.assertEqual(stack("1 ( 2 3 ) 4 \\ 5 6\n7"), [1, 4, 7])
        self.assertEqual(stack("( a\n b ) 5"), [5])
        self.assertEqual(stack("( \\ ) 1\n) 2"), [2])
        self.assertEqual(stack("1 \\\n2"), [1, 2])
        self.kind("1 (2 ) 3", "syntax")
        self.kind("1 x\\y", "undefined")

    def test_whitespace(self):
        self.assertEqual(run("1\r\n2 .\r\n\t3"), ([1, 3], ["2"]))

    def test_emit(self):
        self.assertEqual(out("72 emit 105 emit 32 emit 126 emit"), ["H", "i", " ", "~"])
        self.kind("31 emit", "range")
        self.kind("1 . 127 emit", "range", ["1"])


class Definitions(Base):
    def test_example(self):
        self.assertEqual(run(": sq dup * ; 3 sq . 1 2"), ([1, 2], ["9"]))

    def test_early_binding(self):
        self.assertEqual(stack(": a 1 ; : b a ; : a 2 ; b a"), [1, 2])
        self.assertEqual(stack(": dup dup dup ; 5 dup"), [5, 5, 5])
        self.assertEqual(stack(": + * ; 3 4 +"), [12])
        self.assertEqual(stack(": add + ; : + * ; 3 4 add"), [7])
        self.assertEqual(stack(": f 1 ; : g f f + ; : f 10 ; g f"), [2, 10])

    def test_undefined(self):
        self.kind(": x x ;", "undefined")
        self.kind("1 . : f g ; 2 .", "undefined", ["1"])
        self.kind("1 . g : g 5 ;", "undefined", ["1"])
        self.kind(": f g ; : g 1 ;", "undefined")
        self.kind("1 if nope then", "undefined")
        self.assertEqual(stack("0 if nope then 3"), [3])

    def test_recurse(self):
        self.assertEqual(stack(": fact dup 1 > if dup 1 - recurse * then ; 5 fact"), [120])
        src = ": fib dup 2 < if else dup 1 - recurse swap 2 - recurse + then ; 10 fib"
        self.assertEqual(stack(src), [55])
        self.assertEqual(stack(": f 1 ; : f f recurse ; 0 if f then"), [])

    def test_names(self):
        self.assertEqual(stack(": 1a 5 ; : -x 6 ; 1a -x"), [5, 6])
        self.assertEqual(stack(": I 9 ; 2 0 do I loop"), [9, 9])


class Control(Base):
    def test_if(self):
        self.assertEqual(stack("1 if 10 else 20 then 0 if 30 else 40 then -5 if 50 then 0 if 60 then"),
                         [10, 40, 50])
        self.assertEqual(stack("1 if 0 if 1 else 2 then then"), [2])

    def test_begin_until(self):
        self.assertEqual(stack("0 begin 1 + dup 5 = until"), [5])
        self.assertEqual(stack("begin 7 -1 until"), [7])

    def test_do_loop(self):
        self.assertEqual(stack("5 0 do i loop"), [0, 1, 2, 3, 4])
        self.assertEqual(stack("0 0 do 1 loop 2 5 do 1 loop"), [])
        self.assertEqual(stack("-1 -3 do i loop"), [-3, -2])
        self.assertEqual(stack("3 1 do 2 0 do j i loop loop"), [1, 0, 1, 1, 2, 0, 2, 1])
        self.assertEqual(out(": show i . ; 3 0 do show loop"), ["0", "1", "2"])

    def test_noloop(self):
        self.kind("i", "noloop")
        self.kind("3 0 do j loop", "noloop")
        self.kind(": f i ; 1 0 do loop f", "noloop")


class Steps(Base):
    def test_exact_limit(self):
        self.assertEqual(stack("1 2 +", max_steps=3), [3])
        self.kind("1 2 +", "limit", max_steps=2)
        self.kind("1 . 2 . 3 .", "limit", ["1", "2"], max_steps=4)
        self.assertEqual(run("", max_steps=0), ([], []))
        self.kind("1", "limit", max_steps=0)

    def test_calls_and_control(self):
        self.assertEqual(stack(": f 1 ; f", max_steps=2), [1])
        self.kind(": f 1 ; f", "limit", max_steps=1)
        self.assertEqual(stack("1 if 2 then ( 3 4 5 )", max_steps=2), [2])
        self.assertEqual(stack("3 0 do loop", max_steps=2), [])
        self.assertEqual(stack("3 0 do i drop loop", max_steps=8), [])
        self.kind("3 0 do i drop loop", "limit", max_steps=7)
        self.kind("begin 0 until", "limit", max_steps=1000)
        self.assertEqual(stack(": fact dup 1 > if dup 1 - recurse * then ; 3 fact", max_steps=21), [6])
        self.kind(": fact dup 1 > if dup 1 - recurse * then ; 3 fact", "limit", max_steps=20)

    def test_arguments(self):
        for args in [(b"1",), ("1", -1), ("1", True), ("1", 1.5)]:
            with self.subTest(args=args), self.assertRaises((TypeError, ValueError)):
                run(*args)


class Syntax(Base):
    def test_structure(self):
        bad = ["if", "then", "1 if 2", "else", "1 if 2 else 3 else 4 then", "begin 1", "until", "do",
               "loop", ": f", ":", ": 5 1 ;", ": -0x1 1 ;", ": if 1 ;", ": ( 1 ;", ";", ": f : g ; ;",
               "1 if : f ; then", "recurse", "1 if recurse then", "( 1", ")", "1 if 2 loop",
               "begin 1 then", ": f 1 if ; then", "3 0 do : f ; loop", ": f begin ; until"]
        for src in bad:
            with self.subTest(src=src):
                self.kind(src, "syntax")

    def test_nothing_runs_before_syntax_error(self):
        self.kind("1 . 2 . if", "syntax", [])
        self.kind("1 . : f ; ;", "syntax", [])


if __name__ == "__main__":
    unittest.main()
