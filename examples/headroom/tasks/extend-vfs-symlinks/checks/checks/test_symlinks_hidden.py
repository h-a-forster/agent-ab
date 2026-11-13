import itertools
import unittest

import memfs
from memfs import (AlreadyExists, DirectoryNotEmpty, FileSystem, FsError, InvalidPath,
                   IsADirectory, NotADirectory, NotFound, copy, du, tree, walk)


def sample():
    fs = FileSystem()
    fs.mkdir("/a/b", parents=True)
    fs.write("/a/b/f.txt", "hello")
    fs.write("/a/g.txt", b"xy")
    fs.mkdir("/c")
    return fs


def snapshot(fs, top="/"):
    """Structure of the tree without following links: {path: (kind, payload)}."""
    out = {}

    def rec(path):
        for name in fs.listdir(path):
            child = path.rstrip("/") + "/" + name
            st = fs.lstat(child)
            if st.kind == "symlink":
                out[child] = ("symlink", fs.readlink(child))
            elif st.kind == "dir":
                out[child] = ("dir", None)
                rec(child)
            else:
                out[child] = ("file", fs.read(child))

    rec(top)
    return out


# ---------------------------------------------------------------------------------------------
# Existing behaviour (README invariants) that must survive the change.
# ---------------------------------------------------------------------------------------------


class ExistingBehaviour(unittest.TestCase):
    def test_normalize(self):
        fs = sample()
        self.assertEqual(fs.read("/a/./b/../b//f.txt/"), b"hello")
        with self.assertRaises(InvalidPath):
            fs.read("a/b")
        with self.assertRaises(TypeError):
            fs.read(b"/a")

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
        with self.assertRaises(InvalidPath):
            fs.rm("/")
        with self.assertRaises(NotADirectory):
            fs.listdir("/a/g.txt")
        self.assertFalse(fs.exists("/a/g.txt/x"))
        self.assertFalse(fs.isdir("/nope"))

    def test_stat_and_inodes(self):
        fs = sample()
        self.assertEqual(fs.stat("/").ino, 1)
        st = fs.stat("/a/b/f.txt")
        self.assertEqual((st.kind, st.size), ("file", 5))
        self.assertEqual(fs.stat("/a").size, 2)
        self.assertEqual(fs.stat("/a").kind, "dir")
        self.assertEqual(fs.stat("/a").ino, 2)
        self.assertEqual(fs.stat("/c").ino, 6)

    def test_write_append(self):
        fs = sample()
        self.assertEqual(fs.write("/a/g.txt", "zz", append=True), 2)
        self.assertEqual(fs.read("/a/g.txt"), b"xyzz")
        with self.assertRaises(IsADirectory):
            fs.write("/a", "x")
        with self.assertRaises(NotFound):
            fs.write("/nope/x", "x")

    def test_mkdir_parents(self):
        fs = sample()
        fs.mkdir("/a/b/c/d", parents=True)
        self.assertTrue(fs.isdir("/a/b/c/d"))
        fs.mkdir("/a/b", parents=True, exist_ok=True)
        with self.assertRaises(AlreadyExists):
            fs.mkdir("/a/b", parents=True)
        with self.assertRaises(NotADirectory):
            fs.mkdir("/a/g.txt/x", parents=True)
        with self.assertRaises(AlreadyExists):
            fs.mkdir("/a/g.txt", exist_ok=True)

    def test_rename_keeps_inode(self):
        fs = sample()
        ino = fs.stat("/a/b").ino
        fs.rename("/a/b", "/c/b2")
        self.assertEqual(fs.stat("/c/b2").ino, ino)
        self.assertFalse(fs.exists("/a/b"))

    def test_rename_rules(self):
        fs = sample()
        fs.rename("/a/g.txt", "/a/b/f.txt")
        self.assertEqual(fs.read("/a/b/f.txt"), b"xy")
        with self.assertRaises(AlreadyExists):
            fs.rename("/a/b/f.txt", "/c")
        fs.write("/c/x", "1")
        with self.assertRaises(AlreadyExists):
            fs.rename("/a", "/c/x")
        with self.assertRaises(InvalidPath):
            fs.rename("/a", "/a/b/z")
        fs.rename("/a", "/a")
        self.assertTrue(fs.isdir("/a/b"))

    def test_walk(self):
        fs = sample()
        self.assertEqual(list(walk(fs, "/a")), [
            ("/a", ["b"], ["g.txt"]),
            ("/a/b", [], ["f.txt"]),
        ])

    def test_walk_pruning(self):
        fs = sample()
        fs.mkdir("/a/b2")
        fs.write("/a/b2/h", "h")
        seen = []
        for dirpath, dirnames, _files in walk(fs, "/"):
            seen.append(dirpath)
            if "b" in dirnames:
                dirnames.remove("b")
        self.assertEqual(seen, ["/", "/a", "/a/b2", "/c"])

    def test_tree_and_du(self):
        fs = sample()
        self.assertEqual(tree(fs, "/a"), "/a\n  b/\n    f.txt (5)\n  g.txt (2)")
        self.assertEqual(tree(fs, "/a/g.txt"), "/a/g.txt (2)")
        self.assertEqual(du(fs, "/"), 7)
        self.assertEqual(du(fs, "/a/b/f.txt"), 5)

    def test_copy(self):
        fs = sample()
        copy(fs, "/a", "/c/a2")
        self.assertEqual(fs.read("/c/a2/b/f.txt"), b"hello")
        self.assertNotEqual(fs.stat("/c/a2").ino, fs.stat("/a").ino)
        with self.assertRaises(InvalidPath):
            copy(fs, "/a", "/a/b/a3")
        self.assertFalse(fs.exists("/a/b/a3"))
        with self.assertRaises(AlreadyExists):
            copy(fs, "/a", "/c")


# ---------------------------------------------------------------------------------------------
# New API
# ---------------------------------------------------------------------------------------------


class NewApi(unittest.TestCase):
    def test_exports(self):
        self.assertEqual(memfs.MAX_SYMLINKS, 40)
        self.assertTrue(issubclass(memfs.SymlinkLoop, FsError))

    def test_symlink_and_readlink(self):
        fs = sample()
        before = fs.stat("/c").ino
        fs.symlink("../x/./y/", "/c/l")
        self.assertEqual(fs.readlink("/c/l"), "../x/./y/")
        self.assertEqual(fs.lstat("/c/l").ino, before + 1)
        fs.write("/c/after", "")
        self.assertEqual(fs.stat("/c/after").ino, before + 2)

    def test_symlink_errors(self):
        fs = sample()
        with self.assertRaises(TypeError):
            fs.symlink(b"/a", "/l")
        with self.assertRaises(InvalidPath):
            fs.symlink("", "/l")
        with self.assertRaises(InvalidPath):
            fs.symlink("/a\0b", "/l")
        with self.assertRaises(NotFound):
            fs.symlink("/a", "/nope/l")
        with self.assertRaises(AlreadyExists):
            fs.symlink("/c", "/a/g.txt")
        fs.symlink("/missing", "/dang")
        with self.assertRaises(AlreadyExists):
            fs.symlink("/a", "/dang")
        self.assertEqual(fs.readlink("/dang"), "/missing")
        self.assertFalse(fs.lexists("/l"))

    def test_symlink_parent_through_link(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.symlink("f.txt", "/lb/again")
        self.assertEqual(fs.readlink("/a/b/again"), "f.txt")
        self.assertEqual(fs.read("/a/b/again"), b"hello")

    def test_readlink_errors(self):
        fs = sample()
        with self.assertRaises(InvalidPath):
            fs.readlink("/a/g.txt")
        with self.assertRaises(InvalidPath):
            fs.readlink("/a")
        with self.assertRaises(NotFound):
            fs.readlink("/nope")

    def test_lstat(self):
        fs = sample()
        fs.symlink("/a/b/f.txt", "/lf")
        fs.symlink("/é", "/le")
        st = fs.lstat("/lf")
        self.assertEqual((st.kind, st.size), ("symlink", 10))
        self.assertNotEqual(st.ino, fs.stat("/a/b/f.txt").ino)
        self.assertEqual(fs.lstat("/le").size, 3)
        self.assertEqual(fs.lstat("/a/b/f.txt"), fs.stat("/a/b/f.txt"))
        self.assertEqual(fs.lstat("/a"), fs.stat("/a"))

    def test_islink_lexists_never_raise(self):
        fs = sample()
        fs.symlink("/a", "/la")
        self.assertTrue(fs.islink("/la"))
        self.assertFalse(fs.islink("/a"))
        self.assertFalse(fs.islink("/a/g.txt/x"))
        self.assertFalse(fs.islink("/nope"))
        self.assertFalse(fs.lexists("/a/g.txt/x"))
        self.assertTrue(fs.lexists("/la"))
        self.assertTrue(fs.lexists("/a"))
        fs.symlink("/self", "/self")
        self.assertTrue(fs.islink("/self"))
        self.assertTrue(fs.lexists("/self"))
        self.assertFalse(fs.islink("/self/x"))
        self.assertFalse(fs.lexists("/self/x"))

    def test_realpath(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.symlink("../g.txt", "/a/b/up")
        fs.symlink("/lb/up", "/chain")
        self.assertEqual(fs.realpath("/chain"), "/a/g.txt")
        self.assertEqual(fs.realpath("/lb/f.txt"), "/a/b/f.txt")
        self.assertEqual(fs.realpath("/lb"), "/a/b")
        self.assertEqual(fs.realpath("/"), "/")
        self.assertEqual(fs.realpath("/a/b/"), "/a/b")
        fs.symlink("/", "/root")
        self.assertEqual(fs.realpath("/root"), "/")
        fs.symlink("nothing", "/dang")
        with self.assertRaises(NotFound):
            fs.realpath("/dang")
        with self.assertRaises(NotFound):
            fs.realpath("/nope")


# ---------------------------------------------------------------------------------------------
# Resolution rules 1-6
# ---------------------------------------------------------------------------------------------


class Resolution(unittest.TestCase):
    def test_absolute_and_relative_targets(self):
        fs = sample()
        fs.symlink("/a/b/f.txt", "/abs")
        fs.symlink("b/f.txt", "/a/rel")
        fs.symlink("./b/../g.txt", "/a/rel2")
        self.assertEqual(fs.read("/abs"), b"hello")
        self.assertEqual(fs.read("/a/rel"), b"hello")
        self.assertEqual(fs.read("/a/rel2"), b"xy")

    def test_relative_target_uses_resolved_directory(self):
        fs = sample()
        fs.mkdir("/a/t")
        fs.write("/a/t/data", "T")
        fs.write("/t", "wrong")
        fs.symlink("/a/b", "/p")
        fs.symlink("../t/data", "/a/b/l")
        self.assertEqual(fs.read("/p/l"), b"T")
        self.assertEqual(fs.read("/a/b/l"), b"T")
        self.assertEqual(fs.realpath("/p/l"), "/a/t/data")

    def test_remaining_components_continue_from_target(self):
        fs = sample()
        fs.symlink("b", "/a/lb")
        fs.symlink("/a/lb", "/top")
        self.assertEqual(fs.read("/top/f.txt"), b"hello")
        self.assertEqual(fs.listdir("/top"), ["f.txt"])
        fs.symlink("..", "/a/b/up")
        self.assertEqual(fs.read("/top/up/g.txt"), b"xy")
        self.assertEqual(fs.listdir("/a/b/up/b/up"), ["b", "g.txt", "lb"])

    def test_normalisation_is_textual_first(self):
        fs = sample()
        fs.symlink("/a/b", "/l")
        self.assertEqual(fs.listdir("/l/.."), fs.listdir("/"))
        self.assertTrue(fs.islink("/l/"))
        fs.rm("/l/")
        self.assertFalse(fs.lexists("/l"))
        self.assertTrue(fs.isdir("/a/b"))
        self.assertEqual(fs.listdir("/a/b"), ["f.txt"])

    def _chain(self, fs, n, end="/a/b/f.txt"):
        """n links: /c/k0 -> /c/k1 -> ... -> /c/k{n-1} -> end."""
        for i in range(n):
            target = f"/c/k{i + 1}" if i < n - 1 else end
            fs.symlink(target, f"/c/k{i}")

    def test_chain_of_forty_is_fine(self):
        fs = sample()
        self._chain(fs, 40)
        self.assertEqual(fs.read("/c/k0"), b"hello")
        self.assertEqual(fs.realpath("/c/k0"), "/a/b/f.txt")

    def test_chain_of_forty_one_loops(self):
        fs = sample()
        self._chain(fs, 41)
        with self.assertRaises(memfs.SymlinkLoop):
            fs.read("/c/k0")
        with self.assertRaises(memfs.SymlinkLoop):
            fs.stat("/c/k0")
        self.assertFalse(fs.exists("/c/k0"))
        self.assertFalse(fs.isfile("/c/k0"))
        self.assertEqual(fs.read("/c/k1"), b"hello")

    def test_budget_counts_every_component(self):
        fs = sample()
        fs.symlink("/c", "/dc")
        self._chain(fs, 39)
        self.assertEqual(fs.read("/dc/k0"), b"hello")
        fs2 = sample()
        fs2.symlink("/c", "/dc")
        self._chain(fs2, 40)
        with self.assertRaises(memfs.SymlinkLoop):
            fs2.read("/dc/k0")

    def test_budget_counts_links_in_targets(self):
        fs = sample()
        # 39 links ending at a link to a directory, then a file inside: 40 follows in total.
        self._chain(fs, 39, end="/a/lb")
        fs.symlink("/a/b", "/a/lb")
        self.assertEqual(fs.read("/c/k0/f.txt"), b"hello")
        fs2 = sample()
        self._chain(fs2, 40, end="/a/lb")
        fs2.symlink("/a/b", "/a/lb")
        with self.assertRaises(memfs.SymlinkLoop):
            fs2.read("/c/k0/f.txt")

    def test_self_and_mutual_loops(self):
        fs = sample()
        fs.symlink("/self", "/self")
        fs.symlink("y", "/c/x")
        fs.symlink("x", "/c/y")
        for path in ("/self", "/c/x", "/self/z"):
            with self.subTest(path=path):
                with self.assertRaises(memfs.SymlinkLoop):
                    fs.stat(path)
                self.assertFalse(fs.exists(path))
                self.assertFalse(fs.isdir(path))
        with self.assertRaises(memfs.SymlinkLoop):
            fs.write("/c/x", "data")
        self.assertEqual(fs.lstat("/self").kind, "symlink")

    def test_intermediate_errors(self):
        fs = sample()
        fs.symlink("/a/g.txt", "/lf")
        fs.symlink("/missing", "/dang")
        with self.assertRaises(NotADirectory):
            fs.read("/lf/x")
        with self.assertRaises(NotADirectory):
            fs.lstat("/lf/x")
        with self.assertRaises(NotFound):
            fs.read("/dang/x")
        with self.assertRaises(NotFound):
            fs.write("/dang/x", "1")
        with self.assertRaises(NotFound):
            fs.lstat("/dang/x")

    def test_dangling(self):
        fs = sample()
        fs.symlink("/a/nothing", "/dang")
        for op in (fs.stat, fs.read, fs.listdir, fs.realpath):
            with self.subTest(op=op.__name__):
                with self.assertRaises(NotFound):
                    op("/dang")
        self.assertFalse(fs.exists("/dang"))
        self.assertFalse(fs.isdir("/dang"))
        self.assertFalse(fs.isfile("/dang"))
        self.assertTrue(fs.lexists("/dang"))
        self.assertTrue(fs.islink("/dang"))


# ---------------------------------------------------------------------------------------------
# Operations 7-11
# ---------------------------------------------------------------------------------------------


class Operations(unittest.TestCase):
    def test_follow_for_queries(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.symlink("/a/b/f.txt", "/lf")
        fs.symlink("/lf", "/llf")
        self.assertTrue(fs.isdir("/lb"))
        self.assertFalse(fs.isfile("/lb"))
        self.assertTrue(fs.isfile("/llf"))
        self.assertTrue(fs.exists("/llf"))
        self.assertEqual(fs.stat("/llf"), fs.stat("/a/b/f.txt"))
        self.assertEqual(fs.stat("/lb"), fs.stat("/a/b"))
        self.assertEqual(fs.listdir("/lb"), ["f.txt"])
        self.assertEqual(fs.listdir("/"), ["a", "c", "lb", "lf", "llf"])
        self.assertEqual(fs.stat("/").size, 5)
        with self.assertRaises(IsADirectory):
            fs.read("/lb")
        with self.assertRaises(NotADirectory):
            fs.listdir("/llf")

    def test_write_through_link(self):
        fs = sample()
        fs.symlink("b/f.txt", "/a/lf")
        fs.symlink("/a/lf", "/c/llf")
        self.assertEqual(fs.write("/c/llf", "new"), 3)
        self.assertEqual(fs.read("/a/b/f.txt"), b"new")
        fs.write("/a/lf", "!", append=True)
        self.assertEqual(fs.read("/a/b/f.txt"), b"new!")
        self.assertTrue(fs.islink("/a/lf"))
        self.assertTrue(fs.islink("/c/llf"))
        fs.symlink("/a/b", "/lb")
        with self.assertRaises(IsADirectory):
            fs.write("/lb", "x")

    def test_write_through_dangling_creates_target(self):
        fs = sample()
        fs.symlink("../b/created.txt", "/a/b/../c/../b/x")  # textual: /a/b/x
        fs.symlink("/a/b/x", "/c/d1")
        fs.write("/c/d1", "made")
        self.assertFalse(fs.lexists("/a/created.txt"))
        self.assertEqual(fs.read("/a/b/created.txt"), b"made")
        self.assertTrue(fs.islink("/c/d1"))
        self.assertTrue(fs.islink("/a/b/x"))
        self.assertEqual(fs.lstat("/a/b/x").kind, "symlink")
        self.assertEqual(fs.read("/c/d1"), b"made")

    def test_write_through_dangling_needs_target_parent(self):
        fs = sample()
        fs.symlink("/nodir/file", "/dang")
        with self.assertRaises(NotFound):
            fs.write("/dang", "x")
        self.assertEqual(fs.readlink("/dang"), "/nodir/file")
        self.assertFalse(fs.exists("/nodir"))

    def test_mkdir_final_link(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.symlink("/a/g.txt", "/lf")
        fs.symlink("/a/newdir", "/dang")
        fs.mkdir("/lb", exist_ok=True)
        fs.mkdir("/lb", parents=True, exist_ok=True)
        self.assertTrue(fs.islink("/lb"))
        with self.assertRaises(AlreadyExists):
            fs.mkdir("/lb")
        for path in ("/lf", "/dang"):
            for parents in (False, True):
                with self.subTest(path=path, parents=parents):
                    with self.assertRaises(AlreadyExists):
                        fs.mkdir(path, parents=parents, exist_ok=True)
        self.assertFalse(fs.exists("/a/newdir"))
        self.assertTrue(fs.islink("/dang"))

    def test_mkdir_through_intermediate_links(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.mkdir("/lb/x")
        self.assertTrue(fs.isdir("/a/b/x"))
        fs.mkdir("/lb/y/z/w", parents=True)
        self.assertTrue(fs.isdir("/a/b/y/z/w"))
        self.assertTrue(fs.islink("/lb"))

    def test_mkdir_dangling_intermediate(self):
        fs = sample()
        fs.symlink("/a/nowhere", "/dang")
        before = snapshot(fs)
        with self.assertRaises(NotFound):
            fs.mkdir("/dang/x/y", parents=True)
        with self.assertRaises(NotFound):
            fs.mkdir("/dang/x")
        self.assertEqual(snapshot(fs), before)

    def test_rm_link_not_target(self):
        fs = sample()
        fs.symlink("/a", "/la")
        fs.symlink("/a/g.txt", "/lf")
        fs.rm("/la")
        self.assertFalse(fs.lexists("/la"))
        fs.symlink("/a", "/la")
        fs.rm("/la", recursive=True)
        fs.rm("/lf")
        self.assertEqual(fs.read("/a/b/f.txt"), b"hello")
        self.assertEqual(fs.read("/a/g.txt"), b"xy")
        self.assertEqual(fs.listdir("/"), ["a", "c"])
        fs.symlink("/gone", "/dang")
        fs.rm("/dang")
        self.assertFalse(fs.lexists("/dang"))

    def test_rm_dir_with_links_inside(self):
        fs = sample()
        fs.mkdir("/c/sub")
        fs.symlink("/a", "/c/sub/la")
        fs.symlink("/a/b/f.txt", "/c/lf")
        fs.rm("/c", recursive=True)
        self.assertEqual(snapshot(fs), {
            "/a": ("dir", None), "/a/b": ("dir", None),
            "/a/b/f.txt": ("file", b"hello"), "/a/g.txt": ("file", b"xy"),
        })

    def test_rm_through_intermediate_link(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.rm("/lb/f.txt")
        self.assertEqual(fs.listdir("/a/b"), [])
        self.assertTrue(fs.islink("/lb"))

    def test_rename_moves_link(self):
        fs = sample()
        fs.symlink("g.txt", "/a/rel")
        ino = fs.lstat("/a/rel").ino
        fs.rename("/a/rel", "/c/rel")
        self.assertEqual(fs.lstat("/c/rel").ino, ino)
        self.assertEqual(fs.readlink("/c/rel"), "g.txt")
        self.assertFalse(fs.exists("/c/rel"))
        self.assertEqual(fs.read("/a/g.txt"), b"xy")
        fs.write("/c/g.txt", "other")
        self.assertEqual(fs.read("/c/rel"), b"other")

    def test_rename_link_to_dir_moves_link_only(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.rename("/lb", "/c/lb2")
        self.assertEqual(fs.readlink("/c/lb2"), "/a/b")
        self.assertEqual(fs.listdir("/a/b"), ["f.txt"])
        self.assertFalse(fs.lexists("/lb"))

    def test_rename_onto_link(self):
        fs = sample()
        fs.symlink("/a/b", "/c/ldir")
        fs.symlink("/a/g.txt", "/c/lfile")
        fs.rename("/a/b/f.txt", "/c/ldir")
        self.assertEqual(fs.lstat("/c/ldir").kind, "file")
        self.assertEqual(fs.read("/c/ldir"), b"hello")
        self.assertEqual(fs.listdir("/a/b"), [])
        fs.symlink("/x", "/c/l2")
        fs.rename("/c/l2", "/c/lfile")
        self.assertEqual(fs.readlink("/c/lfile"), "/x")
        self.assertEqual(fs.read("/a/g.txt"), b"xy")
        fs.symlink("/a", "/c/l3")
        with self.assertRaises(AlreadyExists):
            fs.rename("/a/b", "/c/l3")
        self.assertTrue(fs.isdir("/a/b"))
        fs.write("/c/plain", "p")
        fs.rename("/c/l3", "/c/plain")
        self.assertTrue(fs.islink("/c/plain"))

    def test_rename_into_itself_through_link(self):
        fs = sample()
        fs.symlink("/a/b", "/l")
        before = snapshot(fs)
        with self.assertRaises(InvalidPath):
            fs.rename("/a", "/l/x")
        with self.assertRaises(InvalidPath):
            fs.rename("/a/b", "/l/x")
        self.assertEqual(snapshot(fs), before)
        fs.rename("/a/b", "/l/../moved")  # textual: /moved
        self.assertTrue(fs.isdir("/moved"))

    def test_rename_through_intermediate_links(self):
        fs = sample()
        fs.symlink("/a/b", "/lb")
        fs.symlink("/c", "/lc")
        fs.rename("/lb/f.txt", "/lc/f2")
        self.assertEqual(fs.read("/c/f2"), b"hello")
        self.assertEqual(fs.listdir("/a/b"), [])


# ---------------------------------------------------------------------------------------------
# walk, tree, du, copy (12-16)
# ---------------------------------------------------------------------------------------------


def linked():
    fs = sample()
    fs.symlink("/a/b", "/c/lb")        # link to dir
    fs.symlink("../a/g.txt", "/c/lg")  # link to file
    fs.symlink("/nowhere", "/c/ld")    # dangling
    fs.write("/c/z", "zz")
    return fs


class WalkTreeDu(unittest.TestCase):
    def test_walk_no_follow(self):
        fs = linked()
        self.assertEqual(list(walk(fs, "/c")), [
            ("/c", [], ["lb", "ld", "lg", "z"]),
        ])
        self.assertEqual(list(walk(fs, "/c", follow_links=False)), [
            ("/c", [], ["lb", "ld", "lg", "z"]),
        ])

    def test_walk_follow(self):
        fs = linked()
        fs.symlink("/c/loop", "/c/loop")
        self.assertEqual(list(walk(fs, "/c", follow_links=True)), [
            ("/c", ["lb"], ["ld", "lg", "loop", "z"]),
            ("/c/lb", [], ["f.txt"]),
        ])

    def test_walk_top_is_link(self):
        fs = linked()
        fs.symlink("/a", "/la")
        fs.symlink("b", "/a/lb2")
        self.assertEqual(list(walk(fs, "/la/")), [
            ("/la", ["b"], ["g.txt", "lb2"]),
            ("/la/b", [], ["f.txt"]),
        ])
        with self.assertRaises(NotADirectory):
            list(walk(fs, "/c/lg"))
        with self.assertRaises(NotFound):
            list(walk(fs, "/c/ld"))

    def test_walk_each_directory_once(self):
        fs = sample()
        fs.mkdir("/t/b/c", parents=True)
        fs.write("/t/b/c/f", "1")
        fs.symlink("/t/b/c", "/t/a")      # sorts before b: reached first through the link
        fs.symlink("/t", "/t/b/c/up")     # cycle back to top
        result = list(itertools.islice(walk(fs, "/t", follow_links=True), 20))
        self.assertEqual(result, [
            ("/t", ["a", "b"], []),
            ("/t/a", ["up"], ["f"]),
            ("/t/b", ["c"], []),
        ])

    def test_walk_follow_pruning(self):
        fs = linked()
        out = []
        for dirpath, dirnames, _files in walk(fs, "/", follow_links=True):
            out.append(dirpath)
            if dirpath == "/c":
                dirnames.remove("lb")
        self.assertEqual(out, ["/", "/a", "/a/b", "/c"])

    def test_walk_follow_skips_already_yielded(self):
        fs = linked()
        out = [d for d, _, _ in itertools.islice(walk(fs, "/", follow_links=True), 20)]
        self.assertEqual(out, ["/", "/a", "/a/b", "/c"])

    def test_tree(self):
        fs = linked()
        fs.mkdir("/c/sub")
        fs.symlink("../../a", "/c/sub/up")
        self.assertEqual(tree(fs, "/c"), "\n".join([
            "/c",
            "  lb -> /a/b",
            "  ld -> /nowhere",
            "  lg -> ../a/g.txt",
            "  sub/",
            "    up -> ../../a",
            "  z (2)",
        ]))

    def test_tree_top_link(self):
        fs = linked()
        self.assertEqual(tree(fs, "/c/lg"), "/c/lg (2)")
        self.assertEqual(tree(fs, "/c/lb"), "/c/lb\n  f.txt (5)")

    def test_du(self):
        fs = linked()
        # /a: 5 + 2; /c: lb (4) + lg (10) + ld (8) + z (2)
        self.assertEqual(du(fs, "/c"), 24)
        self.assertEqual(du(fs, "/"), 31)
        self.assertEqual(du(fs, "/c/lg"), 2)
        self.assertEqual(du(fs, "/c/lb"), 5)


class Copy(unittest.TestCase):
    def test_copy_link_src(self):
        fs = linked()
        copy(fs, "/c/lg", "/a/b/lg2")
        self.assertEqual(fs.readlink("/a/b/lg2"), "../a/g.txt")
        self.assertFalse(fs.exists("/a/b/lg2"))  # now resolves to /a/a/g.txt
        copy(fs, "/c/lb", "/lb2")
        self.assertEqual(fs.readlink("/lb2"), "/a/b")
        copy(fs, "/c/ld", "/ld2")
        self.assertEqual(fs.readlink("/ld2"), "/nowhere")
        self.assertNotEqual(fs.lstat("/ld2").ino, fs.lstat("/c/ld").ino)

    def test_copy_tree_with_links(self):
        fs = linked()
        fs.mkdir("/d")
        copy(fs, "/c", "/d/c2")
        self.assertEqual(snapshot(fs, "/d"), {
            "/d/c2": ("dir", None),
            "/d/c2/lb": ("symlink", "/a/b"),
            "/d/c2/ld": ("symlink", "/nowhere"),
            "/d/c2/lg": ("symlink", "../a/g.txt"),
            "/d/c2/z": ("file", b"zz"),
        })

    def test_copy_dst_rules(self):
        fs = linked()
        before = snapshot(fs)
        with self.assertRaises(AlreadyExists):
            copy(fs, "/a", "/c/ld")
        with self.assertRaises(NotFound):
            copy(fs, "/nope", "/x")
        self.assertEqual(snapshot(fs), before)
        copy(fs, "/a/g.txt", "/c/lb/g2")
        self.assertEqual(fs.read("/a/b/g2"), b"xy")

    def test_copy_into_itself_through_link(self):
        fs = linked()
        before = snapshot(fs)
        with self.assertRaises(InvalidPath):
            copy(fs, "/a", "/c/lb/inner")
        self.assertEqual(snapshot(fs), before)
        copy(fs, "/c/lb", "/c/lb2")   # a link is copied as a link, not a directory
        self.assertEqual(fs.readlink("/c/lb2"), "/a/b")


if __name__ == "__main__":
    unittest.main()
