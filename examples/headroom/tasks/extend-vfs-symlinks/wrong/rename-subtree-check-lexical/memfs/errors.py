"""Exceptions raised by memfs. Every one of them is an FsError and carries the path."""


class FsError(Exception):
    """Base class. `path` is the (normalised) path the operation failed on."""

    default = "filesystem error"

    def __init__(self, path, message=None):
        self.path = path
        super().__init__(f"{message or self.default}: {path}")


class NotFound(FsError):
    default = "no such file or directory"


class AlreadyExists(FsError):
    default = "already exists"


class NotADirectory(FsError):
    default = "not a directory"


class IsADirectory(FsError):
    default = "is a directory"


class DirectoryNotEmpty(FsError):
    default = "directory not empty"


class InvalidPath(FsError):
    default = "invalid path"


class SymlinkLoop(FsError):
    default = "too many levels of symbolic links"
