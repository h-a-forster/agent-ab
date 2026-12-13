"""memfs: a small in-memory filesystem."""

from .errors import (AlreadyExists, DirectoryNotEmpty, FsError, InvalidPath, IsADirectory,
                     NotADirectory, NotFound, SymlinkLoop)
from .fs import MAX_SYMLINKS, FileSystem
from .nodes import Stat
from .ops import copy
from .walk import du, tree, walk

__all__ = [
    "MAX_SYMLINKS", "AlreadyExists", "DirectoryNotEmpty", "FileSystem", "FsError", "InvalidPath", "IsADirectory",
    "NotADirectory", "NotFound", "Stat", "SymlinkLoop", "copy", "du", "tree", "walk",
]
