"""Pure path helpers. They never look at a filesystem.

A memfs path is an absolute POSIX-style string. `normalize` is the single place where paths are
cleaned up; every FileSystem method passes its path arguments through it first.
"""

from .errors import InvalidPath

ROOT = "/"


def normalize(path):
    """Return the canonical form of an absolute path.

    Empty components and "." are dropped, ".." removes the previous component (".." at the root
    stays at the root), and the result has no trailing slash except for the root itself. This is
    purely textual: "/a/b/../c" is "/a/c" whatever "/a/b" is.
    """
    if not isinstance(path, str):
        raise TypeError(f"path must be a str, not {type(path).__name__}")
    if not path.startswith("/") or "\0" in path:
        raise InvalidPath(path)
    parts = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return ROOT + "/".join(parts)


def split(path):
    """Components of a normalised path; [] for the root."""
    return [part for part in path.split("/") if part]


def join(base, *names):
    """Join a normalised base with relative names and normalise the result."""
    return normalize("/".join([base, *names]))


def parent(path):
    """Parent of a normalised path; the root is its own parent."""
    parts = split(path)
    return ROOT + "/".join(parts[:-1])


def basename(path):
    """Last component of a normalised path; "" for the root."""
    parts = split(path)
    return parts[-1] if parts else ""


def is_within(path, ancestor):
    """True if normalised `path` is `ancestor` or lies below it."""
    if ancestor == ROOT:
        return True
    return path == ancestor or path.startswith(ancestor + "/")
