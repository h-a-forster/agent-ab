import io
import tempfile
import unittest
from pathlib import Path

from syncignore import Matcher, MemoryTree, Rule, normalize_path, parse_rules, scan
from syncignore.cli import main


def tree_with(rule_files, files=(), dirs=()):
    """A MemoryTree holding the given rule files (path -> text) plus empty files."""
    content = dict(rule_files)
    for f in files:
        content.setdefault(f, "")
    return MemoryTree(content, dirs=dirs)


def matcher(rules=None, patterns=(), files=(), rule_file=".syncignore", **more_files):
    rule_files = {}
    if rules is not None:
        rule_files[".syncignore"] = rules
    rule_files.update(more_files.get("extra", {}))
    return Matcher(patterns, tree=tree_with(rule_files, files), rule_file=rule_file)


def where(decision):
    rule = decision.rule
    return None if rule is None else (rule.source, rule.line, rule.text)


# ---------------------------------------------------------------- existing behaviour


class ExistingBehaviour(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_path("./a//b/"), "a/b")
        for bad in ("/a", "a/../b", "", "."):
            with self.assertRaises(ValueError):
                normalize_path(bad)

    def test_simple_globs(self):
        m = Matcher(["*.pyc", "build", "data[0-9]", "?.tmp"])
        self.assertTrue(m.is_ignored("a/b/c.pyc"))
        self.assertTrue(m.is_ignored("src/build/x.o"))
        self.assertTrue(m.is_ignored("data7", is_dir=True))
        self.assertTrue(m.is_ignored("x.tmp"))
        self.assertFalse(m.is_ignored("xy.tmp"))
        self.assertFalse(m.is_ignored("a/main.py"))
        self.assertFalse(m.is_ignored("A.PYC/x"))

    def test_existing_classes(self):
        m = Matcher(["[!a-c]x", "[]q]y", "z["])
        self.assertTrue(m.is_ignored("dx"))
        self.assertFalse(m.is_ignored("bx"))
        self.assertTrue(m.is_ignored("]y"))
        self.assertTrue(m.is_ignored("qy"))
        self.assertTrue(m.is_ignored("z["))

    def test_scan(self):
        tree = MemoryTree({"src/main.py": "", "src/main.pyc": "", "build/out.bin": "",
                           "README": ""}, dirs=["empty"])
        result = scan(tree, Matcher(["*.pyc", "build"]))
        self.assertEqual(result.included, ["README", "src/main.py"])
        self.assertEqual(result.ignored, ["src/main.pyc"])
        self.assertEqual(result.pruned, ["build"])

    def test_bad_paths_raise(self):
        m = Matcher(["x"])
        for bad in ("/a", "a/../b", ""):
            with self.assertRaises(ValueError):
                m.explain(bad)
            with self.assertRaises(ValueError):
                m.is_ignored(bad)


# ---------------------------------------------------------------- rule lines


class RuleLines(unittest.TestCase):
    def test_parse_rules_attributes(self):
        text = ("# comment\n\n!/build/\ndoc/\na/b\n**/x\n  \n\\#hash\n\\!bang\n!\n/\n!/\n"
                "bad\\\ntrail  \t\nkeep\\ \n")
        rules = parse_rules(text, source="s")
        got = [(r.line, r.text, r.negated, r.dir_only, r.anchored) for r in rules]
        self.assertEqual(got, [
            (3, "!/build/", True, True, True),
            (4, "doc/", False, True, False),
            (5, "a/b", False, False, True),
            (6, "**/x", False, False, True),
            (8, "\\#hash", False, False, False),
            (9, "\\!bang", False, False, False),
            (14, "trail", False, False, False),
            (15, "keep\\ ", False, False, False),
        ])
        self.assertTrue(all(isinstance(r, Rule) and r.source == "s" for r in rules))

    def test_crlf(self):
        rules = parse_rules("a.tmp\r\n\r\nb.tmp\r\nc.tmp\r")
        self.assertEqual([(r.line, r.text) for r in rules], [(1, "a.tmp"), (3, "b.tmp"),
                                                             (4, "c.tmp")])
        m = matcher("a.tmp\r\nb.tmp\r\n")
        self.assertTrue(m.is_ignored("x/b.tmp"))

    def test_whitespace(self):
        m = Matcher(["bar  \t", "foo\\ ", " lead"])
        self.assertTrue(m.is_ignored("bar"))
        self.assertTrue(m.is_ignored("foo "))
        self.assertFalse(m.is_ignored("foo"))
        self.assertTrue(m.is_ignored(" lead"))
        self.assertFalse(m.is_ignored("lead"))

    def test_escapes(self):
        m = Matcher(["\\#hash", "\\!bang", "star\\*", "q\\?", "br\\[x]", "back\\\\", "bad\\"])
        for name in ("#hash", "!bang", "star*", "q?", "br[x]", "back\\"):
            self.assertTrue(m.is_ignored(name), name)
        for name in ("starry", "qx", "brx", "bad", "bad\\"):
            self.assertFalse(m.is_ignored(name), name)

    def test_comment_and_blank_globals_skipped_but_counted(self):
        m = Matcher(["# note", "", "*.log", "  ", "x\\"])
        self.assertEqual(where(m.explain("a/b.log")), (None, 3, "*.log"))
        self.assertFalse(m.is_ignored("x"))


# ---------------------------------------------------------------- patterns


class Patterns(unittest.TestCase):
    def test_case_sensitive(self):
        m = Matcher(["*.LOG"])
        self.assertFalse(m.is_ignored("a.log"))
        self.assertTrue(m.is_ignored("a.LOG"))

    def test_star_and_question_do_not_cross_slash(self):
        m = Matcher(["a/*.txt", "b/?/c"])
        self.assertTrue(m.is_ignored("a/x.txt"))
        self.assertFalse(m.is_ignored("a/x/y.txt"))
        self.assertTrue(m.is_ignored("b/q/c"))
        self.assertFalse(m.is_ignored("b/qq/c"))

    def test_class_escapes(self):
        m = Matcher(["v[a\\-z]", "w[\\]]"])
        for name in ("va", "v-", "vz", "w]"):
            self.assertTrue(m.is_ignored(name), name)
        for name in ("vb", "w\\", "wx"):
            self.assertFalse(m.is_ignored(name), name)

    def test_leading_globstar(self):
        m = Matcher(["**/cache/data"])
        for path in ("cache/data", "a/cache/data", "a/b/cache/data"):
            self.assertTrue(m.is_ignored(path), path)
        for path in ("cache/data2", "xcache/data", "data"):
            self.assertFalse(m.is_ignored(path), path)

    def test_middle_globstar(self):
        m = Matcher(["a/**/b"])
        for path in ("a/b", "a/x/b", "a/x/y/b"):
            self.assertTrue(m.is_ignored(path), path)
        for path in ("ab", "a/xb", "x/a/b"):
            self.assertFalse(m.is_ignored(path), path)

    def test_trailing_globstar(self):
        m = Matcher(["docs/**"])
        self.assertFalse(m.is_ignored("docs", is_dir=True))
        self.assertTrue(m.is_ignored("docs/a"))
        self.assertTrue(m.is_ignored("docs/a/b/c"))
        self.assertFalse(m.is_ignored("x/docs/a"))
        m = Matcher(["docs/**/"])
        self.assertFalse(m.is_ignored("docs/readme"))
        self.assertTrue(m.is_ignored("docs/img", is_dir=True))
        self.assertTrue(m.is_ignored("docs/img/a.png"))

    def test_other_double_stars_are_single(self):
        m = Matcher(["a**b", "**.txt", "c/x**"])
        self.assertTrue(m.is_ignored("axyb"))
        self.assertFalse(m.is_ignored("ax/yb"))
        self.assertTrue(m.is_ignored("deep/n.txt"))
        self.assertTrue(m.is_ignored("c/xyz"))
        self.assertFalse(Matcher(["c/x**"]).is_ignored("c/y/x1"))

    def test_anchored_vs_floating(self):
        m = Matcher(["/top", "mid/end", "float"])
        self.assertTrue(m.is_ignored("top"))
        self.assertFalse(m.is_ignored("a/top"))
        self.assertTrue(m.is_ignored("mid/end"))
        self.assertFalse(m.is_ignored("a/mid/end"))
        self.assertTrue(m.is_ignored("a/b/float"))

    def test_directory_only(self):
        m = Matcher(["out/", "/gen/"])
        self.assertFalse(m.is_ignored("out"))
        self.assertTrue(m.is_ignored("out", is_dir=True))
        self.assertTrue(m.is_ignored("a/out", is_dir=True))
        self.assertTrue(m.is_ignored("a/out/x"))
        self.assertFalse(m.is_ignored("a/gen", is_dir=True))
        self.assertTrue(m.is_ignored("gen/x"))


# ---------------------------------------------------------------- precedence


class Precedence(unittest.TestCase):
    def test_last_match_wins_in_file(self):
        m = matcher("*.log\n!keep.log\n")
        self.assertTrue(m.is_ignored("a.log"))
        d = m.explain("x/keep.log")
        self.assertEqual((d.ignored, where(d), d.via), (False, (".syncignore", 2, "!keep.log"),
                                                         None))
        m = matcher("!keep.log\n*.log\n")
        self.assertTrue(m.is_ignored("keep.log"))

    def test_no_rule(self):
        d = matcher("*.log\n").explain("a.txt")
        self.assertEqual((d.ignored, d.rule, d.via), (False, None, None))

    def test_globals_lowest(self):
        m = matcher("!keep.log\n", patterns=["*.log"])
        self.assertFalse(m.is_ignored("keep.log"))
        self.assertTrue(m.is_ignored("other.log"))
        m = matcher("x\n", patterns=["!x"])
        self.assertTrue(m.is_ignored("x"))

    def test_deeper_files_win(self):
        m = matcher("*.log\n!keep.log\n", files=["a/b.txt"],
                    extra={"a/.syncignore": "# a rules\n*.log\n", "x/.syncignore": "!*.tmp\n"})
        d = m.explain("a/keep.log")
        self.assertEqual((d.ignored, where(d)), (True, ("a/.syncignore", 2, "*.log")))
        self.assertEqual(where(m.explain("a/deep/keep.log")), ("a/.syncignore", 2, "*.log"))
        self.assertEqual(where(m.explain("keep.log")), (".syncignore", 2, "!keep.log"))
        self.assertFalse(m.is_ignored("b/keep.log"))

    def test_rule_file_scope_and_anchoring(self):
        m = matcher(None, files=["x"], extra={"docs/.syncignore": "/build\ntmp\nimg/*.png\n"})
        self.assertTrue(m.is_ignored("docs/build", is_dir=True))
        self.assertFalse(m.is_ignored("docs/a/build", is_dir=True))
        self.assertFalse(m.is_ignored("build", is_dir=True))
        self.assertTrue(m.is_ignored("docs/a/b/tmp"))
        self.assertFalse(m.is_ignored("tmp"))
        self.assertFalse(m.is_ignored("other/tmp"))
        self.assertTrue(m.is_ignored("docs/img/a.png"))
        self.assertFalse(m.is_ignored("docs/x/img/a.png"))
        self.assertFalse(m.is_ignored("img/a.png"))

    def test_own_rule_file_does_not_apply_to_directory(self):
        m = matcher(None, extra={"d/.syncignore": "d\n*\n!.syncignore\n"})
        self.assertFalse(m.is_ignored("d", is_dir=True))
        self.assertTrue(m.is_ignored("d/d", is_dir=True))
        self.assertTrue(m.is_ignored("d/f"))
        self.assertFalse(m.is_ignored("d/.syncignore"))


# ---------------------------------------------------------------- excluded directories


class ExcludedDirectories(unittest.TestCase):
    def test_cannot_reinclude_inside_excluded_dir(self):
        m = matcher("logs/\n!logs/keep.txt\n!keep.txt\n")
        d = m.explain("logs/keep.txt")
        self.assertEqual((d.ignored, where(d), d.via), (True, (".syncignore", 1, "logs/"), "logs"))
        d = m.explain("logs/a/b/keep.txt")
        self.assertEqual((d.ignored, d.via), (True, "logs"))

    def test_topmost_ancestor_reported(self):
        m = matcher("a/\nb/\n")
        d = m.explain("a/b/c")
        self.assertEqual((d.via, where(d)), ("a", (".syncignore", 1, "a/")))
        d = m.explain("x/b/c")
        self.assertEqual((d.via, where(d)), ("x/b", (".syncignore", 2, "b/")))

    def test_directory_itself_can_be_reincluded(self):
        m = matcher("build/\n!build/\n*.o\n")
        d = m.explain("build", is_dir=True)
        self.assertEqual((d.ignored, where(d)), (False, (".syncignore", 2, "!build/")))
        self.assertFalse(m.is_ignored("build/x.c"))
        self.assertTrue(m.is_ignored("build/x.o"))

    def test_classic_reinclude_one_dir(self):
        m = matcher("/*\n!/keep/\n")
        self.assertTrue(m.is_ignored("other", is_dir=True))
        self.assertTrue(m.is_ignored("top.txt"))
        self.assertFalse(m.is_ignored("keep/a/b.txt"))

    def test_reinclude_dirs_then_type(self):
        m = matcher("*\n!*/\n!*.txt\n")
        self.assertFalse(m.is_ignored("a/b/c.txt"))
        self.assertTrue(m.is_ignored("a/b/c.bin"))
        self.assertTrue(m.is_ignored(".syncignore"))

    def test_rule_file_inside_excluded_dir_is_not_used(self):
        m = matcher("vendor/\n", extra={"vendor/.syncignore": "!*\n!lib/\n"})
        d = m.explain("vendor/lib/x.c")
        self.assertEqual((d.ignored, d.via, where(d)), (True, "vendor", (".syncignore", 1, "vendor/")))

    def test_ancestor_ignored_by_global(self):
        m = matcher("!tmp/keep\n", patterns=["tmp/"])
        d = m.explain("tmp/keep")
        self.assertEqual((d.ignored, d.via, where(d)), (True, "tmp", (None, 1, "tmp/")))


# ---------------------------------------------------------------- scanning


class Scanning(unittest.TestCase):
    def tree(self):
        return MemoryTree({
            ".syncignore": "*.log\nvendor/\n/.syncignore\n",
            "a.log": "", "a.txt": "",
            "src/.syncignore": "!debug.log\n/gen/\n",
            "src/debug.log": "", "src/main.c": "", "src/gen/g.c": "", "src/x/gen/h.c": "",
            "src/x/debug.log": "",
            "vendor/.syncignore": "!*\n", "vendor/lib.c": "",
        })

    def test_scan_with_rule_files(self):
        tree = self.tree()
        m = Matcher(tree=tree)
        result = scan(tree, m)
        self.assertEqual(result.included, ["a.txt", "src/.syncignore", "src/debug.log",
                                           "src/main.c", "src/x/debug.log", "src/x/gen/h.c"])
        self.assertEqual(result.ignored, [".syncignore", "a.log"])
        self.assertEqual(result.pruned, ["src/gen", "vendor"])
        for path in result.included:
            self.assertFalse(m.is_ignored(path))

    def test_rule_files_disabled(self):
        tree = self.tree()
        for m in (Matcher(["*.c"]), Matcher(["*.c"], tree=tree, rule_file=None)):
            result = scan(tree, m)
            self.assertEqual(result.pruned, [])
            self.assertIn("a.log", result.included)
            self.assertIn("vendor/lib.c", result.ignored)

    def test_custom_rule_file_name(self):
        tree = MemoryTree({".rules": "*.c\n", ".syncignore": "*.txt\n", "a.c": "", "b.txt": ""})
        result = scan(tree, Matcher(tree=tree, rule_file=".rules"))
        self.assertEqual(result.included, [".rules", ".syncignore", "b.txt"])
        self.assertEqual(result.ignored, ["a.c"])

    def test_rule_file_path_that_is_a_directory(self):
        tree = MemoryTree({".syncignore/x": "", "y.c": ""})
        self.assertEqual(scan(tree, Matcher(tree=tree)).included, [".syncignore/x", "y.c"])


# ---------------------------------------------------------------- command line


class CommandLine(unittest.TestCase):
    def run_cli(self, files, argv):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, text in files.items():
                path = root.joinpath(*rel.split("/"))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode("utf-8"))
            out = io.StringIO()
            code = main([tmp] + argv, out)
        return code, out.getvalue().splitlines()

    FILES = {".syncignore": "*.tmp\nlogs/\n", "keep.tmp": "", "a.txt": "", "logs/x.txt": "",
             "sub/.syncignore": "!keep.tmp\n", "sub/keep.tmp": "", "sub/b.tmp": ""}

    def test_listing_uses_rule_files(self):
        code, lines = self.run_cli(self.FILES, ["--show-ignored"])
        self.assertEqual(code, 0)
        self.assertEqual(lines, ["+ .syncignore", "+ a.txt", "+ sub/.syncignore",
                                 "+ sub/keep.tmp", "- keep.tmp", "- sub/b.tmp", "- logs/"])

    def test_listing_without_rule_files_and_with_other_name(self):
        code, lines = self.run_cli(self.FILES, ["--no-rule-files", "--exclude", "*.txt"])
        self.assertEqual(lines, ["+ .syncignore", "+ keep.tmp", "+ sub/.syncignore",
                                 "+ sub/b.tmp", "+ sub/keep.tmp"])
        files = dict(self.FILES, **{".other": "a.txt\n"})
        code, lines = self.run_cli(files, ["--rule-file", ".other"])
        self.assertNotIn("+ a.txt", lines)
        self.assertIn("+ keep.tmp", lines)

    def test_both_rule_file_options_is_usage_error(self):
        with self.assertRaises(SystemExit) as cm:
            self.run_cli(self.FILES, ["--rule-file", "x", "--no-rule-files"])
        self.assertEqual(cm.exception.code, 2)

    def test_explain(self):
        code, lines = self.run_cli(self.FILES, [
            "--exclude", "# c", "--exclude", "*.txt", "--exclude", "!a.txt",
            "--explain", "keep.tmp", "--explain", "./logs/x.txt", "--explain", "sub/keep.tmp",
            "--explain", "a.txt", "--explain", "sub/none.c", "--explain", "logs",
            "--explain", "nested/b.txt"])
        self.assertEqual(code, 0)
        self.assertEqual(lines, [
            "ignored keep.tmp by .syncignore:1: *.tmp",
            "ignored logs/x.txt via logs/ by .syncignore:2: logs/",
            "included sub/keep.tmp by sub/.syncignore:1: !keep.tmp",
            "included a.txt by --exclude:3: !a.txt",
            "included sub/none.c",
            "ignored logs by .syncignore:2: logs/",
            "ignored nested/b.txt by --exclude:2: *.txt",
        ])


if __name__ == "__main__":
    unittest.main()
