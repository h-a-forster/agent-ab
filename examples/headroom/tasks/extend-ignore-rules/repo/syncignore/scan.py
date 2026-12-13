"""Scanning a tree: which files to sync."""

from dataclasses import dataclass, field

from .paths import join


@dataclass
class ScanResult:
    included: list = field(default_factory=list)  # files to sync
    ignored: list = field(default_factory=list)   # files excluded individually
    pruned: list = field(default_factory=list)    # directories excluded with their contents


def scan(tree, matcher):
    """Walk `tree` and sort every file into included or ignored.

    Directories are visited depth first with children in name order (Python string
    order). An ignored directory is recorded in `pruned` and not entered: nothing inside
    it is listed anywhere. Empty directories that are not ignored do not appear in the
    result. All three lists are in visiting order.
    """
    result = ScanResult()
    _scan_dir(tree, matcher, "", result)
    return result


def _scan_dir(tree, matcher, directory, result):
    for name, is_dir in tree.list_dir(directory):
        path = join(directory, name)
        if is_dir:
            if matcher.is_ignored(path, is_dir=True):
                result.pruned.append(path)
            else:
                _scan_dir(tree, matcher, path, result)
        elif matcher.is_ignored(path, is_dir=False):
            result.ignored.append(path)
        else:
            result.included.append(path)


def included_files(tree, matcher):
    """Just the files to sync, in scan order."""
    return scan(tree, matcher).included
