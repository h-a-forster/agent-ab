"""Deciding whether a path is ignored."""

from .paths import components, normalize_path
from .rules import Pattern


class Matcher:
    """Ignores every path that has a component matching one of `patterns`.

    `patterns` is an iterable of `Pattern` objects or pattern strings. A pattern that
    matches a directory name ignores everything below that directory too, which is why
    every component of the path is tested, not just the last one.
    """

    def __init__(self, patterns=()):
        self.patterns = [p if isinstance(p, Pattern) else Pattern(p) for p in patterns]

    def is_ignored(self, path, is_dir=False):
        """True if `path` (relative to the tree root) is excluded from syncing.

        `is_dir` says whether the path itself is a directory; every ancestor is one.
        """
        path = normalize_path(path)
        for name in components(path):
            if any(p.matches_name(name) for p in self.patterns):
                return True
        return False
