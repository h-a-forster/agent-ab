import io
import tempfile
import unittest
from pathlib import Path

from syncignore import Matcher, MemoryTree, normalize_path, scan
from syncignore.cli import main


class PathTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_path("./a//b/"), "a/b")
        for bad in ("/a", "a/../b", "", "."):
            with self.assertRaises(ValueError):
                normalize_path(bad)


class MatcherTest(unittest.TestCase):
    def test_globs(self):
        m = Matcher(["*.pyc", "build", "data[0-9]", "?.tmp"])
        self.assertTrue(m.is_ignored("a/b/c.pyc"))
        self.assertTrue(m.is_ignored("src/build/x.o"))
        self.assertTrue(m.is_ignored("data7", is_dir=True))
        self.assertTrue(m.is_ignored("x.tmp"))
        self.assertFalse(m.is_ignored("xy.tmp"))
        self.assertFalse(m.is_ignored("a/main.py"))
        self.assertFalse(m.is_ignored("A.PYC/x"))


class ScanTest(unittest.TestCase):
    def test_scan(self):
        tree = MemoryTree({"src/main.py": "", "src/main.pyc": "", "build/out.bin": "",
                           "README": ""}, dirs=["empty"])
        result = scan(tree, Matcher(["*.pyc", "build"]))
        self.assertEqual(result.included, ["README", "src/main.py"])
        self.assertEqual(result.ignored, ["src/main.pyc"])
        self.assertEqual(result.pruned, ["build"])


class CliTest(unittest.TestCase):
    def test_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keep.txt").write_text("k")
            (root / "skip.tmp").write_text("s")
            (root / "cache").mkdir()
            (root / "cache" / "x").write_text("x")
            out = io.StringIO()
            code = main([tmp, "--exclude", "*.tmp", "--exclude", "cache", "--show-ignored"], out)
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().splitlines(), ["+ keep.txt", "- skip.tmp", "- cache/"])


if __name__ == "__main__":
    unittest.main()
