"""The in-memory FileSystem."""

from . import paths
from .errors import (AlreadyExists, DirectoryNotEmpty, FsError, InvalidPath, IsADirectory,
                     NotADirectory, NotFound)
from .nodes import Directory, File, stat_of


def _as_bytes(data):
    if isinstance(data, str):
        return data.encode("utf-8")
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    raise TypeError(f"data must be str or bytes, not {type(data).__name__}")


class FileSystem:
    """A tree of directories and files held in memory.

    The root directory "/" always exists and has inode number 1; every node created later gets
    the next integer. All path arguments go through `paths.normalize` first.
    """

    def __init__(self):
        self._next_ino = 1
        self.root = self._new(Directory)

    def _new(self, cls, *args):
        node = cls(self._next_ino, *args)
        self._next_ino += 1
        return node

    # -- lookup -------------------------------------------------------------------------------

    def _lookup(self, path):
        """The node at normalised `path`.

        Raises NotFound if a component is missing and NotADirectory if a component other than
        the last one is not a directory.
        """
        node = self.root
        for name in paths.split(path):
            if not isinstance(node, Directory):
                raise NotADirectory(path)
            child = node.children.get(name)
            if child is None:
                raise NotFound(path)
            node = child
        return node

    def _parent(self, path):
        """(directory, name): the directory that holds the last component of `path`, and that
        component. The directory must exist; the entry itself need not."""
        if path == paths.ROOT:
            raise InvalidPath(path)
        holder = self._lookup(paths.parent(path))
        if not isinstance(holder, Directory):
            raise NotADirectory(path)
        return holder, paths.basename(path)

    # -- queries ------------------------------------------------------------------------------

    def stat(self, path):
        return stat_of(self._lookup(paths.normalize(path)))

    def exists(self, path):
        try:
            self._lookup(paths.normalize(path))
        except FsError:
            return False
        return True

    def isdir(self, path):
        try:
            return isinstance(self._lookup(paths.normalize(path)), Directory)
        except FsError:
            return False

    def isfile(self, path):
        try:
            return isinstance(self._lookup(paths.normalize(path)), File)
        except FsError:
            return False

    def listdir(self, path):
        """Sorted names of the entries of a directory."""
        path = paths.normalize(path)
        node = self._lookup(path)
        if not isinstance(node, Directory):
            raise NotADirectory(path)
        return sorted(node.children)

    def read(self, path):
        path = paths.normalize(path)
        node = self._lookup(path)
        if isinstance(node, Directory):
            raise IsADirectory(path)
        return node.data

    # -- mutations ----------------------------------------------------------------------------

    def mkdir(self, path, parents=False, exist_ok=False):
        """Create a directory.

        Without `parents` the parent must already exist. With `parents`, missing ancestors are
        created too (existing ancestors must be directories). If the path already exists, it is
        an error unless `exist_ok` is true and the existing entry is a directory.
        """
        path = paths.normalize(path)
        if parents:
            holder = self.root
            names = paths.split(path)
            for i, name in enumerate(names):
                child = holder.children.get(name)
                if child is None:
                    for missing in names[i:]:
                        child = self._new(Directory)
                        holder.children[missing] = child
                        holder = child
                    return
                if not isinstance(child, Directory):
                    if i == len(names) - 1:
                        raise AlreadyExists(path)
                    raise NotADirectory(path)
                holder = child
            if not exist_ok:
                raise AlreadyExists(path)
            return
        if path == paths.ROOT:
            if exist_ok:
                return
            raise AlreadyExists(path)
        holder, name = self._parent(path)
        existing = holder.children.get(name)
        if existing is not None:
            if exist_ok and isinstance(existing, Directory):
                return
            raise AlreadyExists(path)
        holder.children[name] = self._new(Directory)

    def write(self, path, data, append=False):
        """Create or overwrite (or with `append`, extend) a file. Returns the bytes written.

        `data` is bytes or str (encoded as UTF-8). The parent directory must exist.
        """
        path = paths.normalize(path)
        data = _as_bytes(data)
        if path == paths.ROOT:
            raise IsADirectory(path)
        holder, name = self._parent(path)
        node = holder.children.get(name)
        if node is None:
            holder.children[name] = self._new(File, data)
        elif isinstance(node, Directory):
            raise IsADirectory(path)
        elif append:
            node.data += data
        else:
            node.data = data
        return len(data)

    def rm(self, path, recursive=False):
        """Remove a file or directory. A non-empty directory needs `recursive`."""
        path = paths.normalize(path)
        holder, name = self._parent(path)
        node = holder.children.get(name)
        if node is None:
            raise NotFound(path)
        if isinstance(node, Directory) and node.children and not recursive:
            raise DirectoryNotEmpty(path)
        del holder.children[name]

    def rename(self, src, dst):
        """Move the entry at `src` to `dst`, keeping the node (and so its inode number).

        The parent of `dst` must exist. An existing file at `dst` is replaced when `src` is a
        file; an existing directory at `dst`, or any existing entry when `src` is a directory,
        raises AlreadyExists. A directory cannot be moved into itself or below itself
        (InvalidPath). Renaming a path to itself does nothing.
        """
        src = paths.normalize(src)
        dst = paths.normalize(dst)
        src_holder, src_name = self._parent(src)
        node = src_holder.children.get(src_name)
        if node is None:
            raise NotFound(src)
        dst_holder, dst_name = self._parent(dst)
        if src == dst:
            return
        if isinstance(node, Directory) and paths.is_within(dst, src):
            raise InvalidPath(dst)
        existing = dst_holder.children.get(dst_name)
        if existing is not None and (isinstance(existing, Directory)
                                     or isinstance(node, Directory)):
            raise AlreadyExists(dst)
        del src_holder.children[src_name]
        dst_holder.children[dst_name] = node
