"""Tree traversal on top of the public FileSystem API: walk, tree and du."""

from . import paths
from .errors import NotADirectory, NotFound


def walk(fs, top="/", follow_links=False):
    """Yield (dirpath, dirnames, filenames) for `top` and every directory below it.

    Depth-first and top-down: a directory is yielded before its subdirectories, and the
    subdirectories are visited in sorted name order. `dirnames` and `filenames` are sorted.
    As with os.walk, removing names from `dirnames` before the walk resumes prunes them.
    `dirpath` values are built by joining names onto the normalised `top`.

    `top` itself is followed if it is a link. Below it, links are listed in `filenames` and
    not followed, unless `follow_links` is true: then a link to a directory is listed in
    `dirnames` and descended into. Each directory (by inode) is yielded at most once.
    """
    top = paths.normalize(top)
    if not fs.isdir(top):
        if fs.exists(top):
            raise NotADirectory(top)
        raise NotFound(top)
    yield from _walk(fs, top, follow_links, set())


def _walk(fs, path, follow_links, seen):
    seen.add(fs.stat(path).ino)
    dirnames, filenames = [], []
    for name in fs.listdir(path):
        child = paths.join(path, name)
        if fs.islink(child) and not follow_links:
            filenames.append(name)
        elif fs.isdir(child):
            dirnames.append(name)
        else:
            filenames.append(name)
    yield path, dirnames, filenames
    for name in list(dirnames):
        if name in dirnames:
            child = paths.join(path, name)
            if fs.stat(child).ino not in seen:
                yield from _walk(fs, child, follow_links, seen)


def tree(fs, top="/"):
    """A text picture of the tree under `top`, one entry per line, joined with "\\n".

    The first line is the normalised `top`. Each entry below it is indented by two spaces per
    level (two for the entries of `top`), in sorted order, subdirectories expanded in place:
    a directory is shown as "name/", a file as "name (size)" and a link as "name -> target"
    (never expanded). If `top` is a file, the picture is the single line "top (size)"; `top`
    itself is followed if it is a link.
    """
    top = paths.normalize(top)
    if not fs.isdir(top):
        return f"{top} ({fs.stat(top).size})"
    lines = [top]
    _tree(fs, top, 1, lines)
    return "\n".join(lines)


def _tree(fs, path, depth, lines):
    indent = "  " * depth
    for name in fs.listdir(path):
        child = paths.join(path, name)
        if fs.islink(child):
            lines.append(f"{indent}{name} -> {fs.readlink(child)}")
        elif fs.isdir(child):
            lines.append(f"{indent}{name}/")
            _tree(fs, child, depth + 1, lines)
        else:
            lines.append(f"{indent}{name} ({fs.stat(child).size})")


def du(fs, top="/"):
    """Total size in bytes of the files at or below `top` (directories count 0).

    Links below `top` count their own size (the length of the target) and are not followed."""
    top = paths.normalize(top)
    if not fs.isdir(top):
        return fs.stat(top).size
    total = 0
    for dirpath, _dirnames, filenames in walk(fs, top):
        for name in filenames:
            total += fs.lstat(paths.join(dirpath, name)).size
    return total
