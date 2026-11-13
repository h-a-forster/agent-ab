Add symbolic links to `memfs`, the in-memory filesystem in this repository. Read `README.md`
first: its API and its six invariants stay true, and everything not mentioned below keeps its
current behaviour. The feature touches `errors.py`, `nodes.py`, `fs.py`, `walk.py`, `ops.py`
and `__init__.py`.

## New API

- `memfs.SymlinkLoop`: a new `FsError` subclass. `memfs.MAX_SYMLINKS = 40`.
- `FileSystem.symlink(target, path)` creates a link at `path` whose target is the string
  `target`, stored verbatim (not normalised; it need not exist). A non-string target is a
  `TypeError`; an empty target or one containing a NUL character is `InvalidPath`. The parent of
  `path` must exist (links in it are followed as usual). If anything already exists at `path`,
  including a link (dangling or not), it raises `AlreadyExists`. A link is a new node and gets
  the next inode number like any other node.
- `FileSystem.readlink(path)` returns the stored target string. If the entry is not a link it
  raises `InvalidPath` (`NotFound` if there is no entry).
- `FileSystem.lstat(path)` is `stat` except that when the last component is a link it describes
  the link itself: `Stat("symlink", size, ino)` where `size` is the length of the target in
  UTF-8 bytes and `ino` is the link's own inode number. For anything else it equals `stat`.
- `FileSystem.islink(path)` and `FileSystem.lexists(path)` return booleans and never raise
  `FsError`. `lexists` is true for any existing entry, a dangling link included.
- `FileSystem.realpath(path)` returns the normalised path of the entry that `path` refers to
  after following every link, so it contains no link. It raises `NotFound` if that entry does
  not exist (for example a dangling link). `realpath("/")` is `"/"`.

## Resolving paths

1. Following a link: an absolute target (starting with `/`) is resolved from the root. A
   relative target is appended to the resolved path of the directory that contains the link
   (that directory's own path after all links in it have been followed, not the path the caller
   wrote) and the result is normalised textually, so `..` in a target goes up from that
   directory. Any remaining components of the path being looked up continue from the link's
   target. A target may lead to further links, which are followed in turn.
2. Links in non-final components of a path are always followed. A link in the final component
   is followed by every operation except `lstat`, `readlink`, `islink`, `lexists`, `symlink`,
   `rm`, `rename` (both arguments) and `copy`'s `src` and `dst` (see below); those act on the
   link itself.
3. Normalisation stays purely textual and happens first (invariant 1): `/l/..` is `/` even if
   `/l` is a link, and `/l/` is the same path as `/l`, so `rm("/l/")` removes the link `/l`.
4. Loop limit: a single path lookup may follow at most `MAX_SYMLINKS` links in total, counting
   every link it follows in any component, including links reached through other links'
   targets. Following one more raises `SymlinkLoop`. So a chain of 40 links ending at a file
   reads fine, a chain of 41 raises `SymlinkLoop`, and a link to itself raises `SymlinkLoop`.
   `exists`, `isdir` and `isfile` return False in that case.
5. In a non-final component, a link to something that is not a directory raises
   `NotADirectory` and a dangling link raises `NotFound`.
6. A dangling link (its target does not exist): `stat`, `read`, `listdir` and `realpath` raise
   `NotFound`; `exists`, `isdir` and `isfile` return False; `lexists` and `islink` return True.

## Operations

7. `stat`, `read`, `write`, `listdir`, `isdir`, `isfile` and `exists` follow links. `stat` of a
   link reports the entry at the end of the chain (its kind, size and inode number).
   `listdir` of a directory includes the names of the links in it.
8. `write` through a link to a file overwrites (or with `append`, extends) that file. `write`
   through a dangling link creates the file where the link chain points (the parent of that
   location must exist, otherwise `NotFound`); the link itself stays a link.
9. `mkdir` never creates anything through a link. If the final component is an existing link:
   with `exist_ok=True` and the link resolving to a directory, it does nothing; otherwise it
   raises `AlreadyExists`. With `parents=True`, links to directories in the middle of the path
   are followed and missing directories are created inside their targets; a dangling link in
   the middle of the path raises `NotFound` and nothing is created.
10. `rm` removes the link itself, never anything at its target, also with `recursive=True` and
    a link to a directory (it never raises `DirectoryNotEmpty` for a link). Removing a directory
    recursively removes the links inside it and leaves their targets alone.
11. `rename` moves the link node itself (same inode); its target string is unchanged, so a
    relative link may resolve somewhere else, or dangle, at its new place. For `rename`, a link
    at `src` or `dst` is treated like a file whatever it points to: an existing file or link at
    `dst` is replaced when `src` is a file or a link, and a directory `src` onto a link at `dst`
    raises `AlreadyExists`. Moving a directory
    into itself or below itself is judged on resolved locations: `InvalidPath` if the directory
    that will hold `dst` (after following links) is the moved directory or lies below it. For
    example, with `/l` a link to `/d/sub`, `rename("/d", "/l/x")` raises `InvalidPath`.
12. `walk(fs, top="/", follow_links=False)`: `top` itself is followed if it is a link (and
    `dirpath` values still start with the normalised `top` as given, e.g. `"/l"`, `"/l/sub"`).
    Below `top`, with `follow_links=False` every link is listed in `filenames`, whatever it
    points to, and is never descended into. With `follow_links=True`, a link that resolves to a
    directory is listed in `dirnames` and descended into (its `dirpath` goes through the link
    name, e.g. `"/top/l"`), while other links (to files, dangling, or looping) are listed in
    `filenames`.
13. In both modes each directory, identified by inode number, is yielded at most once per walk:
    when the walk is about to descend into a directory whose inode number it has already
    yielded, it skips it (the name still appears in its parent's `dirnames`). The order is the
    existing one (depth-first, top-down, sorted), so the first path reached in that order wins.
    Pruning `dirnames` works as before.
14. `tree`: `top` is followed as in `walk` (a link to a file gives the single line
    `"top (size)"` with the target's size). Below `top`, a link is the single line
    `"name -> target"` (the stored target, verbatim), indented like any entry and never expanded.
15. `du`: `top` is followed as in `walk` (a `top` that is a link to a file gives that file's
    size). Below `top`, each link counts its `lstat` size (length of its target in UTF-8 bytes)
    and is not followed.
16. `copy(fs, src, dst)` never follows links. If `src` is a link, `dst` becomes a new link with
    the same target string (a dangling `src` link is fine). Links inside a copied directory are
    recreated as links with the same target strings. Anything at `dst`, including a dangling
    link, raises `AlreadyExists`. The parent of `dst` is followed. The "into itself" check for a
    directory `src` is judged on resolved locations, as for `rename`. As before, nothing is
    created when a check fails.
