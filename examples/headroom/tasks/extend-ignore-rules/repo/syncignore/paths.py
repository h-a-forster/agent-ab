"""Relative paths inside a synced tree.

A path is a string of `/`-separated components relative to the tree root, for example
`docs/img/logo.png`. The root itself is the empty string.
"""


def normalize_path(path):
    """Canonical form of a relative path.

    Backslashes are NOT separators (they are legal in file names on most systems). Empty
    components and `.` components are dropped, so `./a//b/` becomes `a/b`. Raises
    ValueError for non-strings, absolute paths (leading `/`), `..` components and the
    empty path.
    """
    if not isinstance(path, str):
        raise ValueError("path must be a string")
    if path.startswith("/"):
        raise ValueError(f"absolute path not allowed: {path!r}")
    parts = [p for p in path.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise ValueError(f"'..' not allowed: {path!r}")
    if not parts:
        raise ValueError("empty path")
    return "/".join(parts)


def components(path):
    """The components of a normalised path (`"a/b/c"` -> `["a", "b", "c"]`)."""
    return path.split("/") if path else []


def basename(path):
    return path.rsplit("/", 1)[-1]


def parent(path):
    """The parent directory (`"a/b/c"` -> `"a/b"`, `"a"` -> `""`)."""
    return path.rsplit("/", 1)[0] if "/" in path else ""


def join(directory, name):
    return f"{directory}/{name}" if directory else name


def ancestors(path):
    """Proper ancestor directories from the top down, root excluded.

    `"a/b/c"` -> `["a", "a/b"]`; `"a"` -> `[]`.
    """
    parts = components(path)
    return ["/".join(parts[:i]) for i in range(1, len(parts))]
