"""Command line: list what a sync run would copy.

    python -m syncignore ROOT [--exclude PATTERN]... [--show-ignored]

Prints one line per included file, `+ path`, in scan order. With `--show-ignored` it
then prints `- path` for every individually ignored file and `- path/` for every pruned
directory (ignored files first, then pruned directories, each in scan order). Exit
status 0 on success, 2 for usage errors (argparse) and bad patterns.
"""

import argparse
import sys
from pathlib import Path

from .matcher import Matcher
from .paths import normalize_path
from .scan import scan
from .tree import DiskTree


def build_parser():
    parser = argparse.ArgumentParser(prog="syncignore", description=__doc__.splitlines()[0])
    parser.add_argument("root", help="directory to scan")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATTERN",
                        help="ignore pattern (repeatable)")
    parser.add_argument("--show-ignored", action="store_true",
                        help="also list ignored files and pruned directories")
    files = parser.add_mutually_exclusive_group()
    files.add_argument("--rule-file", default=".syncignore", metavar="NAME",
                       help="name of per-directory rule files (default .syncignore)")
    files.add_argument("--no-rule-files", action="store_true", help="ignore rule files")
    parser.add_argument("--explain", action="append", default=[], metavar="PATH",
                        help="say which rule decides PATH (repeatable)")
    return parser


def _describe(path, decision):
    verdict = "ignored" if decision.ignored else "included"
    if decision.rule is None:
        return f"{verdict} {path}"
    rule = decision.rule
    source = rule.source if rule.source is not None else "--exclude"
    via = f" via {decision.via}/" if decision.via is not None else ""
    return f"{verdict} {path}{via} by {source}:{rule.line}: {rule.text}"


def main(argv=None, out=None):
    out = out if out is not None else sys.stdout
    args = build_parser().parse_args(argv)
    tree = DiskTree(args.root)
    rule_file = None if args.no_rule_files else args.rule_file
    matcher = Matcher(args.exclude, tree=tree, rule_file=rule_file)
    if args.explain:
        for raw in args.explain:
            try:
                path = normalize_path(raw)
            except ValueError as exc:
                print(f"syncignore: {exc}", file=sys.stderr)
                return 2
            is_dir = Path(args.root).joinpath(*path.split("/")).is_dir()
            out.write(_describe(path, matcher.explain(path, is_dir)) + "\n")
        return 0
    result = scan(tree, matcher)
    for path in result.included:
        out.write(f"+ {path}\n")
    if args.show_ignored:
        for path in result.ignored:
            out.write(f"- {path}\n")
        for path in result.pruned:
            out.write(f"- {path}/\n")
    return 0
