"""The in-memory FileSystem."""

from . import paths
from .errors import (AlreadyExists, DirectoryNotEmpty, FsError, InvalidPath, IsADirectory,
                     NotADirectory, NotFound, SymlinkLoop)
from .nodes import Directory, File, Symlink, stat_of

MAX_SYMLINKS = 40


def _as_bytes(data):
    if isinstance(data, str):
        return data.encode("utf-8")
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    raise TypeError(f"data must be str or bytes, not {type(data).__name__}")


class FileSystem:
    """A tree of directories, files and symbolic links held in memory.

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

    def _resolve(self, path, follow=True):
        """Resolve normalised `path`: (holder, holder_path, name, node).

        `holder` is the directory that holds the final entry, `holder_path` its resolved path,
        `name` the entry's name and `node` the entry (None if missing). Links in non-final
        components are always followed; a link in the final component only if `follow`.
        For the root, (None, None, "", root).
        """
        names = paths.split(path)
        node, node_path, i, followed = self.root, paths.ROOT, 0, 0
        while i < len(names):
            name = names[i]
            last = i == len(names) - 1
            child = node.children.get(name)
            if isinstance(child, Symlink) and (follow or not last):
                followed += 1
                if followed >= MAX_SYMLINKS:
                    raise SymlinkLoop(path)
                if child.target.startswith("/"):
                    base = paths.normalize(child.target)
                else:
                    base = paths.join(node_path, child.target)
                names = paths.split(base) + names[i + 1:]
                node, node_path, i = self.root, paths.ROOT, 0
                continue
            if last:
                return node, node_path, name, child
            if child is None:
                raise NotFound(path)
            if not isinstance(child, Directory):
                raise NotADirectory(path)
            node, node_path, i = child, paths.join(node_path, name), i + 1
        return None, None, "", self.root

    def _lookup(self, path, follow=True):
        node = self._resolve(path, follow)[3]
        if node is None:
            raise NotFound(path)
        return node

    # -- queries ------------------------------------------------------------------------------

    def stat(self, path):
        return stat_of(self._lookup(paths.normalize(path)))

    def lstat(self, path):
        return stat_of(self._lookup(paths.normalize(path), follow=False))

    def _check(self, path, follow, kind):
        try:
            node = self._lookup(paths.normalize(path), follow)
        except FsError:
            return False
        return kind is None or isinstance(node, kind)

    def exists(self, path):
        return self._check(path, True, None)

    def lexists(self, path):
        return self._check(path, False, None)

    def isdir(self, path):
        return self._check(path, True, Directory)

    def isfile(self, path):
        return self._check(path, True, File)

    def islink(self, path):
        return self._check(path, False, Symlink)

    def readlink(self, path):
        path = paths.normalize(path)
        node = self._lookup(path, follow=False)
        if not isinstance(node, Symlink):
            raise InvalidPath(path)
        return node.target

    def realpath(self, path):
        path = paths.normalize(path)
        holder, holder_path, name, node = self._resolve(path)
        if node is None:
            raise NotFound(path)
        if holder is None:
            return paths.ROOT
        return paths.join(holder_path, name)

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

    def symlink(self, target, path):
        """Create a symbolic link at `path` pointing to `target` (stored verbatim)."""
        if not isinstance(target, str):
            raise TypeError(f"target must be a str, not {type(target).__name__}")
        path = paths.normalize(path)
        if not target or "\0" in target:
            raise InvalidPath(path)
        if path == paths.ROOT:
            raise AlreadyExists(path)
        holder, _holder_path, name, node = self._resolve(path, follow=False)
        if node is not None:
            raise AlreadyExists(path)
        holder.children[name] = self._new(Symlink, target)

    def mkdir(self, path, parents=False, exist_ok=False):
        """Create a directory.

        Without `parents` the parent must already exist. With `parents`, missing ancestors are
        created too (existing ancestors must be directories or links to directories). If the
        path already exists, it is an error unless `exist_ok` is true and the existing entry is
        a directory or a link to one. Nothing is ever created through a link.
        """
        path = paths.normalize(path)
        if path == paths.ROOT:
            if exist_ok:
                return
            raise AlreadyExists(path)
        if parents:
            names = paths.split(path)
            for i in range(len(names)):
                prefix = paths.ROOT + "/".join(names[: i + 1])
                last = i == len(names) - 1
                holder, _hp, _name, node = self._resolve(prefix, follow=False)
                if node is None:
                    for missing in names[i:]:
                        child = self._new(Directory)
                        holder.children[missing] = child
                        holder = child
                    return
                if isinstance(node, Symlink):
                    if last:
                        break
                    try:
                        node = self._lookup(prefix)
                    except NotFound:
                        raise NotFound(path) from None
                if not isinstance(node, Directory):
                    if last:
                        raise AlreadyExists(path)
                    raise NotADirectory(path)
        holder, _hp, name, existing = self._resolve(path, follow=False)
        if existing is not None:
            if exist_ok and self.isdir(path):
                return
            raise AlreadyExists(path)
        holder.children[name] = self._new(Directory)

    def write(self, path, data, append=False):
        """Create or overwrite (or with `append`, extend) a file. Returns the bytes written.

        `data` is bytes or str (encoded as UTF-8). The parent directory must exist. Links are
        followed; writing through a dangling link creates the file it points to.
        """
        path = paths.normalize(path)
        data = _as_bytes(data)
        holder, _hp, name, node = self._resolve(path)
        if holder is None:
            raise IsADirectory(path)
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
        """Remove a file, link or directory. A non-empty directory needs `recursive`.

        A link is removed itself; its target is never touched.
        """
        path = paths.normalize(path)
        if path == paths.ROOT:
            raise InvalidPath(path)
        holder, _hp, name, node = self._resolve(path, follow=False)
        if node is None:
            raise NotFound(path)
        if isinstance(node, Directory) and node.children and not recursive:
            raise DirectoryNotEmpty(path)
        del holder.children[name]

    def rename(self, src, dst):
        """Move the entry at `src` to `dst`, keeping the node (and so its inode number).

        The parent of `dst` must exist. An existing file or link at `dst` is replaced when
        `src` is a file or link; an existing directory at `dst`, or any existing entry when
        `src` is a directory, raises AlreadyExists. A directory cannot be moved into itself or
        below itself, judged on resolved locations (InvalidPath). Renaming an entry to itself
        does nothing. Links in the final component of either path are not followed.
        """
        src = paths.normalize(src)
        dst = paths.normalize(dst)
        if paths.ROOT in (src, dst):
            raise InvalidPath(paths.ROOT)
        src_holder, src_hp, src_name, node = self._resolve(src, follow=False)
        if node is None:
            raise NotFound(src)
        dst_holder, dst_hp, dst_name, existing = self._resolve(dst, follow=False)
        if src_holder is dst_holder and src_name == dst_name:
            return
        if isinstance(node, Directory) and paths.is_within(dst_hp,
                                                           paths.join(src_hp, src_name)):
            raise InvalidPath(dst)
        if existing is not None and (isinstance(existing, Directory)
                                     or isinstance(node, Directory)):
            raise AlreadyExists(dst)
        del src_holder.children[src_name]
        dst_holder.children[dst_name] = node
