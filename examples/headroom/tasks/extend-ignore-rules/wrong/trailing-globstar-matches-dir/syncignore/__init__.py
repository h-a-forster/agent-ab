"""syncignore: decide which files a backup/sync run copies."""

from .glob import compile_glob
from .matcher import Decision, Matcher
from .paths import normalize_path
from .rules import Rule, parse_rules
from .scan import ScanResult, included_files, scan
from .tree import DiskTree, MemoryTree, walk_paths

__all__ = [
    "DiskTree", "Matcher", "MemoryTree", "Rule", "ScanResult", "compile_glob",
    "included_files", "normalize_path", "parse_rules", "scan", "walk_paths",
]
