"""syncignore: decide which files a backup/sync run copies."""

from .glob import compile_glob
from .matcher import Matcher
from .paths import normalize_path
from .rules import Pattern, parse_patterns
from .scan import ScanResult, included_files, scan
from .tree import DiskTree, MemoryTree, walk_paths

__all__ = [
    "DiskTree", "Matcher", "MemoryTree", "Pattern", "ScanResult", "compile_glob",
    "included_files", "normalize_path", "parse_patterns", "scan", "walk_paths",
]
