# memfs

A small in-memory filesystem: directories and files in a tree, addressed by absolute
POSIX-style paths.

```python
from memfs import FileSystem, copy, du, tree, walk

fs = FileSystem()
fs.mkdir("/srv/www", parents=True)
fs.write("/srv/www/index.html", "<h1>hi</h1>")
fs.read("/srv/www/index.html")      # b'<h1>hi</h1>'
fs.listdir("/srv")                  # ['www']
copy(fs, "/srv/www", "/srv/backup")
print(tree(fs, "/srv"))
# /srv
#   backup/
#     index.html (11)
#   www/
#     index.html (11)
```

## Modules

* `memfs/paths.py`  pure path helpers (`normalize`, `split`, `join`, `parent`, `basename`, `is_within`)
* `memfs/nodes.py`  `File`, `Directory`, and the `Stat(kind, size, ino)` record
* `memfs/errors.py` the exception classes, all subclasses of `FsError`
* `memfs/fs.py`     `FileSystem`: `mkdir`, `write`, `read`, `listdir`, `stat`, `exists`, `isdir`,
  `isfile`, `rm`, `rename`
* `memfs/walk.py`   `walk`, `tree`, `du`
* `memfs/ops.py`    `copy`

## Invariants

1. Paths are absolute strings. Every path argument is normalised first by `paths.normalize`,
   which is purely textual: empty and `.` components are dropped, `..` removes the previous
   component (and stays at the root), and trailing slashes disappear. So `/a/b/../c/` is
   `/a/c`. A path that does not start with `/` or contains a NUL character is `InvalidPath`;
   a non-string is a `TypeError`.
2. Errors: a missing component is `NotFound`; a component that is not a directory where a
   directory is needed (in the middle of a path, or for `listdir`) is `NotADirectory`;
   reading or writing a directory is `IsADirectory`; creating over an existing entry is
   `AlreadyExists`; removing a non-empty directory without `recursive` is `DirectoryNotEmpty`;
   removing or renaming the root, or moving a directory below itself, is `InvalidPath`.
3. `exists`, `isdir` and `isfile` never raise `FsError`; they return False instead.
4. Inode numbers: the root is 1 and each new node gets the next integer, never reused.
   `rename` moves the node itself (same inode); `copy` creates new nodes.
5. `listdir`, `walk` and `tree` list names in sorted order. `walk` is depth-first, top-down,
   and prunes subdirectories removed from `dirnames` (like `os.walk`).
6. A failing operation leaves the filesystem unchanged.

Run the tests with `python -m unittest discover -s tests -t .`.
