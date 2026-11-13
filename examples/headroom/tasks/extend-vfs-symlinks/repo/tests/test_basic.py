import unittest

from memfs import (AlreadyExists, DirectoryNotEmpty, FileSystem, InvalidPath, IsADirectory,
                   NotADirectory, NotFound, copy, du, tree, walk)


def sample():
    fs = FileSystem()
    fs.mkdir("/a/b", parents=True)
    fs.write("/a/b/f.txt", "hello")
    fs.write("/a/g.txt", b"xy")
    fs.mkdir("/c")
    return fs


class Basics(unittest.TestCase):
    def test_normalize(self):
        fs = sample()
        self.assertEqual(fs.read("/a/./b/../b//f.txt/"), b"hello")
        with self.assertRaises(InvalidPath):
            fs.read("a/b")

    def test_errors(self):
        fs = sample()
        with self.assertRaises(NotFound):
            fs.read("/nope")
        with self.assertRaises(NotADirectory):
            fs.read("/a/g.txt/x")
        with self.assertRaises(IsADirectory):
            fs.read("/a")
        with self.assertRaises(AlreadyExists):
            fs.mkdir("/a")
        with self.assertRaises(DirectoryNotEmpty):
            fs.rm("/a")

    def test_stat_and_inodes(self):
        fs = sample()
        self.assertEqual(fs.stat("/").ino, 1)
        st = fs.stat("/a/b/f.txt")
        self.assertEqual((st.kind, st.size), ("file", 5))
        self.assertEqual(fs.stat("/a").size, 2)

    def test_rename_keeps_inode(self):
        fs = sample()
        ino = fs.stat("/a/b").ino
        fs.rename("/a/b", "/c/b2")
        self.assertEqual(fs.stat("/c/b2").ino, ino)
        self.assertFalse(fs.exists("/a/b"))

    def test_walk(self):
        fs = sample()
        self.assertEqual(list(walk(fs, "/a")), [
            ("/a", ["b"], ["g.txt"]),
            ("/a/b", [], ["f.txt"]),
        ])

    def test_tree_and_du(self):
        fs = sample()
        self.assertEqual(tree(fs, "/a"), "/a\n  b/\n    f.txt (5)\n  g.txt (2)")
        self.assertEqual(du(fs, "/"), 7)

    def test_copy(self):
        fs = sample()
        copy(fs, "/a", "/c/a2")
        self.assertEqual(fs.read("/c/a2/b/f.txt"), b"hello")
        self.assertNotEqual(fs.stat("/c/a2").ino, fs.stat("/a").ino)


if __name__ == "__main__":
    unittest.main()
