"""The objects a FileSystem is made of, and the Stat record it reports."""

from dataclasses import dataclass


class Node:
    """An entry in the tree. `ino` is unique within its FileSystem and never reused."""

    kind = "node"

    def __init__(self, ino):
        self.ino = ino

    def size(self):
        raise NotImplementedError


class File(Node):
    kind = "file"

    def __init__(self, ino, data=b""):
        super().__init__(ino)
        self.data = bytes(data)

    def size(self):
        return len(self.data)


class Directory(Node):
    kind = "dir"

    def __init__(self, ino):
        super().__init__(ino)
        self.children = {}

    def size(self):
        return len(self.children)


@dataclass(frozen=True)
class Stat:
    """What stat() reports: kind ("file" or "dir"), size and inode number.

    The size of a file is its length in bytes; the size of a directory is its number of entries.
    """

    kind: str
    size: int
    ino: int


def stat_of(node):
    return Stat(node.kind, node.size(), node.ino)
