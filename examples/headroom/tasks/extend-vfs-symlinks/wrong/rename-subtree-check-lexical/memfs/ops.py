"""Compound operations built on the public FileSystem API."""

from . import paths
from .errors import AlreadyExists, InvalidPath, NotFound


def copy(fs, src, dst):
    """Copy the file or directory tree at `src` to the new path `dst`.

    `dst` must not exist and its parent must. The copy gets new nodes (new inode numbers);
    `src` is unchanged. A directory cannot be copied into itself or below itself (InvalidPath).
    Nothing is created if any of these checks fails. Links are never followed: a link (`src`
    itself or one inside the tree) is copied as a new link with the same target.
    """
    src = paths.normalize(src)
    dst = paths.normalize(dst)
    if not fs.lexists(src):
        raise NotFound(src)
    if fs.lexists(dst):
        raise AlreadyExists(dst)
    if not fs.isdir(paths.parent(dst)):
        raise NotFound(dst)
    if (not fs.islink(src) and fs.isdir(src)
            and paths.is_within(fs.realpath(paths.parent(dst)), fs.realpath(src))):
        raise InvalidPath(dst)
    _copy(fs, src, dst)


def _copy(fs, src, dst):
    if fs.islink(src):
        fs.symlink(fs.readlink(src), dst)
    elif fs.isdir(src):
        fs.mkdir(dst)
        for name in fs.listdir(src):
            _copy(fs, paths.join(src, name), paths.join(dst, name))
    else:
        fs.write(dst, fs.read(src))
