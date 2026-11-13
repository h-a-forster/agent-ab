# syncignore

Decides which files a backup/sync run copies. A scan walks a tree and sorts every file
into *included* or *ignored*; an ignored directory is *pruned* (not entered at all).

```python
from syncignore import Matcher, MemoryTree, scan

tree = MemoryTree({"src/main.py": "", "src/main.pyc": "", "build/out.bin": ""})
result = scan(tree, Matcher(["*.pyc", "build"]))
result.included   # ['src/main.py']
result.ignored    # ['src/main.pyc']
result.pruned     # ['build']
```

Command line: `python -m syncignore ROOT --exclude '*.tmp' --show-ignored`.

## Modules

* `paths.py`    relative path helpers (`normalize_path`, `parent`, `ancestors`, ...)
* `glob.py`     single-name globs (`*`, `?`, `[...]`) compiled to regexes
* `rules.py`    `Pattern`, `parse_patterns`
* `matcher.py`  `Matcher.is_ignored(path, is_dir=False)`
* `tree.py`     `MemoryTree` (tests), `DiskTree` (real directories), `walk_paths`
* `scan.py`     `scan(tree, matcher) -> ScanResult(included, ignored, pruned)`
* `cli.py`      the command line

## Current rules

Patterns are one flat list. Each pattern is a glob for a single name and is tested
against every component of the path, so `build` ignores a `build` directory anywhere
together with everything below it, and `*.pyc` ignores those files at any depth.

## Invariants

1. Paths are relative, `/`-separated, normalised by `normalize_path`; backslash is never a
   separator. The root is `""` and is never ignored.
2. Matching is case-sensitive on every platform.
3. If a directory is ignored, everything below it is ignored too, and `scan` never lists
   or reads anything inside it.
4. `scan` visits directories depth first, children sorted by name (Python string
   order); its three lists are in visiting order and no path appears twice.
5. `Matcher.is_ignored` gives the same answer as `scan` for every path in the tree.
6. Nothing writes to the tree.

Run the tests with `python -m unittest discover -s tests -t .`.
