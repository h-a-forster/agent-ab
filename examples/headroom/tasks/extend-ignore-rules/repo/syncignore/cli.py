"""Command line: list what a sync run would copy.

    python -m syncignore ROOT [--exclude PATTERN]... [--show-ignored]

Prints one line per included file, `+ path`, in scan order. With `--show-ignored` it
then prints `- path` for every individually ignored file and `- path/` for every pruned
directory (ignored files first, then pruned directories, each in scan order). Exit
status 0 on success, 2 for usage errors (argparse) and bad patterns.
"""

import argparse
import sys

from .matcher import Matcher
from .scan import scan
from .tree import DiskTree


def build_parser():
    parser = argparse.ArgumentParser(prog="syncignore", description=__doc__.splitlines()[0])
    parser.add_argument("root", help="directory to scan")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATTERN",
                        help="ignore pattern (repeatable)")
    parser.add_argument("--show-ignored", action="store_true",
                        help="also list ignored files and pruned directories")
    return parser


def main(argv=None, out=None):
    out = out if out is not None else sys.stdout
    args = build_parser().parse_args(argv)
    try:
        matcher = Matcher(args.exclude)
    except ValueError as exc:
        print(f"syncignore: {exc}", file=sys.stderr)
        return 2
    result = scan(DiskTree(args.root), matcher)
    for path in result.included:
        out.write(f"+ {path}\n")
    if args.show_ignored:
        for path in result.ignored:
            out.write(f"- {path}\n")
        for path in result.pruned:
            out.write(f"- {path}/\n")
    return 0
