import unittest

from acl import AclError, Decision, Policy


def allow_any(pattern):
    return Policy.parse(f"allow read {pattern} to *\n")


class Globs(unittest.TestCase):
    def ok(self, pattern, path):
        return allow_any(pattern).check("u", "read", path).allowed

    def test_doublestar(self):
        for path, want in [("/docs", True), ("/docs/a", True), ("/docs/a/b", True),
                           ("/doc", False), ("/docsx", False), ("/", False)]:
            with self.subTest(path=path):
                self.assertIs(self.ok("/docs/**", path), want)
        for path in ["/", "/a", "/a/b/c"]:
            self.assertTrue(self.ok("/**", path))

    def test_doublestar_middle(self):
        for path, want in [("/a/z", True), ("/a/b/c/z", True), ("/a/z/z", True),
                           ("/a/b", False), ("/z", False)]:
            with self.subTest(path=path):
                self.assertIs(self.ok("/a/**/z", path), want)
        self.assertTrue(self.ok("/**/x/**", "/x"))
        self.assertTrue(self.ok("/**/x/**", "/p/x/q/r"))
        self.assertFalse(self.ok("/**/x/**", "/p/y/q"))

    def test_star_and_question(self):
        self.assertTrue(self.ok("/docs/*", "/docs/a"))
        self.assertFalse(self.ok("/docs/*", "/docs"))
        self.assertFalse(self.ok("/docs/*", "/docs/a/b"))
        self.assertTrue(self.ok("/r/*.md", "/r/.md"))
        self.assertTrue(self.ok("/r/*.md", "/r/notes.md"))
        self.assertFalse(self.ok("/r/*.md", "/r/notes.mdx"))
        self.assertTrue(self.ok("/r/v?", "/r/v1"))
        self.assertFalse(self.ok("/r/v?", "/r/v"))
        self.assertFalse(self.ok("/r/v?", "/r/v12"))
        self.assertTrue(self.ok("/r/*/x", "/r/anything/x"))

    def test_literal_chars_and_case(self):
        self.assertTrue(self.ok("/a.b/[x]+", "/a.b/[x]+"))
        self.assertFalse(self.ok("/a.b", "/aXb"))
        self.assertFalse(self.ok("/Docs", "/docs"))

    def test_root_pattern(self):
        self.assertTrue(self.ok("/", "/"))
        self.assertFalse(self.ok("/", "/a"))


class Precedence(unittest.TestCase):
    def test_more_literal_segments_win(self):
        p = Policy.parse("deny read /docs/** to *\nallow read /docs/public/** to *\n")
        self.assertEqual(p.check("u", "read", "/docs/public/x"), Decision(True, 2))
        self.assertEqual(p.check("u", "read", "/docs/private"), Decision(False, 1))

    def test_fixed_segments_second(self):
        p = Policy.parse("allow read /docs/** to *\ndeny read /docs/* to *\n"
                         "allow read /docs/*/* to *\n")
        self.assertEqual(p.check("u", "read", "/docs/a"), Decision(False, 2))
        self.assertEqual(p.check("u", "read", "/docs/a/b"), Decision(True, 3))
        self.assertEqual(p.check("u", "read", "/docs/a/b/c"), Decision(True, 1))

    def test_literal_beats_fixed(self):
        # /x/y/** has 2 literal, 2 fixed; /x/*/* has 1 literal, 3 fixed
        p = Policy.parse("deny read /x/*/* to *\nallow read /x/y/** to *\n")
        self.assertEqual(p.check("u", "read", "/x/y/z"), Decision(True, 2))
        p = Policy.parse("deny read /x/y?/z to *\nallow read /x/**/z to *\n")
        self.assertEqual(p.check("u", "read", "/x/y1/z"), Decision(False, 1))

    def test_subject_rank(self):
        text = ("group staff: ann bob\n"
                "deny read /f to *\n"
                "allow read /f to @staff\n"
                "deny read /f to bob\n")
        p = Policy.parse(text)
        self.assertEqual(p.check("ann", "read", "/f"), Decision(True, 3))
        self.assertEqual(p.check("bob", "read", "/f"), Decision(False, 4))
        self.assertEqual(p.check("cy", "read", "/f"), Decision(False, 2))
        self.assertEqual(p.check(None, "read", "/f"), Decision(False, 2))

    def test_direct_name_in_mixed_list(self):
        p = Policy.parse("group g: ann\nallow read /f to @g\ndeny read /f to @g,ann\n")
        self.assertEqual(p.check("ann", "read", "/f"), Decision(False, 3))

    def test_pattern_before_subject(self):
        p = Policy.parse("deny read /** to ann\nallow read /f to *\n")
        self.assertEqual(p.check("ann", "read", "/f"), Decision(True, 2))

    def test_conditions_rank_and_logic(self):
        text = ("allow read /f to *\n"
                "deny read /f to * if tier=free\n"
                "allow read /f to * if tier=free and paid!=no\n")
        p = Policy.parse(text)
        self.assertEqual(p.check("u", "read", "/f"), Decision(True, 1))
        self.assertEqual(p.check("u", "read", "/f", {"tier": "free"}), Decision(True, 3))
        self.assertEqual(p.check("u", "read", "/f", {"tier": "free", "paid": "no"}),
                         Decision(False, 2))
        self.assertEqual(p.check("u", "read", "/f", {"tier": "Free"}), Decision(True, 1))

    def test_subject_before_conditions(self):
        p = Policy.parse("allow read /f to ann\ndeny read /f to * if a=1 and b=2\n")
        self.assertEqual(p.check("ann", "read", "/f", {"a": "1", "b": "2"}), Decision(True, 1))

    def test_deny_wins_full_tie(self):
        p = Policy.parse("allow read /f to *\ndeny read /f to *\nallow read /f to *\n")
        self.assertEqual(p.check("u", "read", "/f"), Decision(False, 2))

    def test_earliest_line_among_equals(self):
        text = "# header\n\ndeny read /f to *\n\ndeny read,write /f to *\n"
        p = Policy.parse(text.replace("\n", "\r\n"))
        self.assertEqual(p.check("u", "read", "/f"), Decision(False, 3))
        self.assertEqual(p.check("u", "write", "/f"), Decision(False, 5))

    def test_default(self):
        self.assertEqual(Policy.parse("").check("u", "read", "/"), Decision(False, None))
        p = Policy.parse("# c\ndefault allow\ndeny write /** to *\n")
        self.assertEqual(p.check("u", "read", "/x"), Decision(True, None))
        self.assertEqual(p.check("u", "write", "/x"), Decision(False, 3))
        p = Policy.parse("default deny\nallow * /** to *\n")
        self.assertEqual(p.check("u", "anything", "/x"), Decision(True, 2))

    def test_actions(self):
        p = Policy.parse("allow read,list /** to *\n")
        self.assertTrue(p.check("u", "list", "/").allowed)
        self.assertFalse(p.check("u", "write", "/").allowed)


class Groups(unittest.TestCase):
    def test_nested_any_depth_defined_later(self):
        text = ("allow read /f to @all\n"
                "group all: @staff zed\n"
                "group staff: @ops\n"
                "group ops: ann\n")
        p = Policy.parse(text)
        self.assertEqual(p.check("ann", "read", "/f"), Decision(True, 1))
        self.assertEqual(p.check("zed", "read", "/f"), Decision(True, 1))
        self.assertEqual(p.check("ops", "read", "/f"), Decision(False, None))

    def test_anonymous_only_star(self):
        p = Policy.parse("group g: ann\nallow read /f to @g\nallow read /p to *\n")
        self.assertFalse(p.check(None, "read", "/f").allowed)
        self.assertTrue(p.check(None, "read", "/p").allowed)

    def test_group_errors(self):
        bad = ["group a: @a\n", "group a: @b\ngroup b: @c\ngroup c: @a\n", "group a: @nope\n",
               "allow read /f to @nope\n", "group a: x\ngroup a: y\n", "group a:\n",
               "group a : x\n", "group A: x\n", "group a: B\n"]
        for text in bad:
            with self.subTest(text=text), self.assertRaises(AclError):
                Policy.parse(text)
        Policy.parse("group a: @b x\ngroup b: x\n")  # diamond-free sharing is fine


class Errors(unittest.TestCase):
    def test_parse_errors(self):
        bad = [
            "permit read /f to *", "default maybe", "default allow\ndefault deny",
            "default allow extra", "allow read /f *", "allow read /f to", "allow read f to *",
            "allow read /f/ to *", "allow read //f to *", "allow read /a//b to *",
            "allow read /a/b** to *", "allow read /**x to *", "allow read,* /f to *",
            "allow read, /f to *", "allow Read /f to *", "allow read /f to ann,,bob",
            "allow read /f to Ann", "allow read /f to * when a=1", "allow read /f to * if",
            "allow read /f to * if a", "allow read /f to * if a=", "allow read /f to * if a=b=c",
            "allow read /f to * if a=1 or b=2", "allow read /f to * if a=1 and",
            "allow read /f to * if A=1", "allow read /f to * if a=x!y", "allow read /f to * if a==1",
        ]
        for text in bad:
            with self.subTest(text=text), self.assertRaises(AclError):
                Policy.parse(text)

    def test_check_errors(self):
        p = Policy.parse("allow * /** to *")
        for user, action, path in [("u", "read", "f"), ("u", "read", "/f/"), ("u", "read", "//f"),
                                   ("u", "read", "/a//b"), ("u", "read", ""), ("U", "read", "/"),
                                   ("", "read", "/"), ("u", "Read", "/"), ("u", "", "/")]:
            with self.subTest(user=user, action=action, path=path), self.assertRaises(AclError):
                p.check(user, action, path)

    def test_error_type(self):
        self.assertTrue(issubclass(AclError, ValueError))


if __name__ == "__main__":
    unittest.main()
