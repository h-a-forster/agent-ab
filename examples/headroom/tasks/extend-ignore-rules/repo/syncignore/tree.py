"""File trees the scanner can walk: an in-memory tree for tests and a real directory."""

from pathlib import Path

from .paths import ancestors, join, normalize_path, parent


class MemoryTree:
    """A tree described by a mapping of file paths to contents.

    `files` maps relative paths to `str` or `bytes` contents; every ancestor of a file is
    a directory. `dirs` lists extra (possibly empty) directories. A path cannot be both a
    file and a directory.
    """

    def __init__(self, files=None, dirs=()):
        self._files = {}
        self._dirs = {""}
        for path, content in (files or {}).items():
            path = normalize_path(path)
            if isinstance(content, str):
                content = content.encode("utf-8")
            if not isinstance(content, bytes):
                raise ValueError(f"content of {path!r} must be str or bytes")
            self._files[path] = content
            self._dirs.update(ancestors(path))
        for path in dirs:
            path = normalize_path(path)
            self._dirs.add(path)
            self._dirs.update(ancestors(path))
        clash = self._dirs & set(self._files)
        if clash:
            raise ValueError(f"paths are both file and directory: {sorted(clash)}")

    def is_dir(self, path):
        return path in self._dirs

    def is_file(self, path):
        return path in self._files

    def read_bytes(self, path):
        try:
            return self._files[path]
        except KeyError:
            raise FileNotFoundError(path) from None

    def read_text(self, path):
        return self.read_bytes(path).decode("utf-8")

    def list_dir(self, path):
        """`(name, is_dir)` for every direct child of directory `path`, sorted by name."""
        if path not in self._dirs:
            raise NotADirectoryError(path)
        children = {}
        for f in self._files:
            if parent(f) == path:
                children[f.rsplit("/", 1)[-1]] = False
        for d in self._dirs:
            if d and parent(d) == path:
                children[d.rsplit("/", 1)[-1]] = True
        return sorted(children.items())


class DiskTree:
    """A real directory. Symbolic links are listed as files and never followed."""

    def __init__(self, root):
        self.root = Path(root)
        if not self.root.is_dir():
            raise NotADirectoryError(str(root))

    def _full(self, path):
        return self.root.joinpath(*path.split("/")) if path else self.root

    def is_dir(self, path):
        full = self._full(path)
        return full.is_dir() and not full.is_symlink()

    def is_file(self, path):
        full = self._full(path)
        return full.is_symlink() or full.is_file()

    def read_bytes(self, path):
        return self._full(path).read_bytes()

    def read_text(self, path):
        return self.read_bytes(path).decode("utf-8")

    def list_dir(self, path):
        entries = []
        for child in self._full(path).iterdir():
            entries.append((child.name, child.is_dir() and not child.is_symlink()))
        return sorted(entries)


def walk_paths(tree, directory=""):
    """Every path in the tree below `directory`, depth first, children in name order."""
    for name, is_dir in tree.list_dir(directory):
        path = join(directory, name)
        yield path, is_dir
        if is_dir:
            yield from walk_paths(tree, path)
