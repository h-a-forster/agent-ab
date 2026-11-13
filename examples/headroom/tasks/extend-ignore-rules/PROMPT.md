`syncignore` (read `README.md`) decides what a backup/sync run copies, using one flat list of
single-name globs. Replace that with the rule language below, add per-directory rule files and
an `explain()` that names the deciding rule, and wire it through the scanner and the command
line. The work touches at least `glob.py`, `rules.py`, `matcher.py`, `scan.py`/`tree.py` as
needed, `cli.py` and `__init__.py`. This text is the complete specification of what will be
checked; it is similar to `.gitignore` but where they differ, follow this text. README
invariants 1-6 still hold.

## 1. Rule lines

A rule file is decoded as UTF-8 and split into lines at `\n`; a `\r` right before a `\n` (or
at the very end of the text) belongs to the line ending, not the line. Line numbers are
1-based and count every line, including blank lines and comments. Each line (and each global
pattern, section 4) is processed in this order:

a. Trailing whitespace: while the line ends with a space or tab that is not immediately
   preceded by a backslash, remove that last character. The result is the rule's `text`.
   Leading whitespace is kept and is part of the pattern.
b. A line that is now empty, or whose first character is `#`, is not a rule.
c. If the first character is `!`, the rule is *negated* and the `!` is removed.
d. Escapes: in the rest of the line a backslash makes the next character literal (`\*`,
   `\?`, `\[`, `\\`, `\ `, `\!`, `\#`; so `\!a` and `\#a` match the names `!a` and `#a`). A
   pattern that ends in a single unpaired backslash is invalid and the line is not a rule.
   Patterns in the check never contain `\/`.
e. If the pattern ends with `/`, the rule is *directory-only* and that one `/` is removed.
f. If the pattern still contains a `/` anywhere, the rule is *anchored*; otherwise it is
   *floating*. Then one leading `/`, if present, is removed.
g. If the pattern is now empty (`/`, `!`, `!/`), the line is not a rule.

## 2. Pattern syntax

- `*` matches any run of characters other than `/` (possibly empty); `?` matches exactly one
  character other than `/`.
- `[...]` works as today (`glob.py`: sets, ranges, `[!...]` negation, `]` first is literal, an
  unclosed `[` is a literal `[`) and never matches `/`. In addition, inside a class a
  backslash makes the next character a literal member; an escaped `-` never forms a range
  (`[a\-z]` matches `a`, `-` and `z` only).
- In an anchored pattern, a segment (part between slashes) that is exactly `**` is special:
  as the first segment (`**/x`) it matches zero or more leading directories; between two
  segments (`a/**/b`) it matches zero or more directories (`a/b`, `a/x/b`, `a/x/y/b`); as the
  last segment (`a/**`) it matches everything inside `a` at any depth, but not `a` itself.
  Every other `**` (in a floating pattern, or within a segment such as `a**b` or `**.txt`)
  behaves exactly like `*`.
- Everything else matches itself. Matching is case-sensitive.

## 3. What a rule matches

Each rule has a *base directory*: the directory containing its rule file, or the root `""` for
global patterns and for the root rule file. A rule applies only to paths strictly inside its
base directory; let `rel` be the path relative to the base directory.
- A directory-only rule matches only directories.
- A floating rule matches when its pattern matches the last component of `rel`.
- An anchored rule matches when its pattern matches the whole of `rel`.

## 4. Rule sources and precedence

- *Global patterns*: the `patterns` passed to `Matcher` (and `--exclude` on the command line),
  each a single rule line processed as in section 1. Entries that are not rules (blank,
  comments, invalid) are skipped silently; nothing raises `ValueError` for `/` or `!` any
  more.
- *Rule files*: when the matcher has a tree and `rule_file` is not `None`, a directory D (the
  root included) has rules when `tree.is_file(join(D, rule_file))` is true; that file is read
  with `tree.read_text`. A rule file is only ever read for a directory that is not ignored.
  Rule files are otherwise ordinary files: `scan` lists them as included or ignored like any
  other file (a rule file that ignores itself still applies).

To decide a path P (normalised with `normalize_path`; P is a directory when `is_dir` is true,
and every proper ancestor of P is a directory):

1. Decide every proper ancestor A of P from the top down, as a directory, by these same
   rules. If one is ignored, P is ignored; the deciding rule is the one that decided the
   topmost ignored ancestor, and that ancestor is the `via`. Nothing inside an ignored
   directory can be re-included, whatever later or deeper rules say.
2. Otherwise the candidate rules for P, from lowest to highest precedence, are: the global
   patterns in list order, then the root rule file's rules in line order, then the rules of
   the rule file of each proper ancestor directory of P from the top down, in line order.
   (A directory's own rule file never applies to the directory itself.) The last candidate
   that matches P decides: a negated rule means included, any other rule means ignored. If
   none matches, P is included and there is no deciding rule. `via` is `None`.

## 5. Python API

- `parse_rules(text, source=None)` returns the rules of `text` (section 1) as a list of
  `Rule` in line order. `Rule` has attributes `source` (as given), `line` (1-based line
  number), `text` (after step 1a, so `!`, `/` and escapes are still in it), and the bools
  `negated`, `dir_only`, `anchored`. Export `parse_rules` and `Rule` from the package.
- `Matcher(patterns=(), tree=None, rule_file=".syncignore")`: `patterns` is an iterable of
  strings. Rules from rule files have `source` = the rule file's path relative to the root
  (`.syncignore`, `docs/.syncignore`); global patterns have `source=None` and `line` = their
  1-based position in `patterns` (skipped entries count).
- `Matcher.explain(path, is_dir=False)` returns an object with attributes `ignored` (bool),
  `rule` (the deciding `Rule` or `None`) and `via` (the ignored ancestor's path, or `None`).
  `Matcher.is_ignored(path, is_dir=False)` is `explain(path, is_dir).ignored`. Both raise
  `ValueError` for paths `normalize_path` rejects.
- `scan(tree, matcher)` keeps its signature and behaviour (pruning, ordering); it uses only the
  matcher, so rule files are honoured when the matcher was built with that tree.
  `Pattern` and `parse_patterns` may be changed or removed.

## 6. Command line

`python -m syncignore ROOT [--exclude PATTERN]... [--show-ignored] [--rule-file NAME |
--no-rule-files] [--explain PATH]...` (`main(argv, out)` in `cli.py` as today).

- Rule files named `.syncignore` are read from ROOT's tree by default; `--rule-file NAME`
  changes the name and `--no-rule-files` turns them off. Giving both is a usage error
  (argparse exits with status 2). `--exclude` values are global patterns in the given order.
- Without `--explain` the output is the listing, unchanged in format.
- With one or more `--explain PATH`, nothing else is printed; instead one line per PATH, in
  argument order, for `normalize_path(PATH)` (shown as P below), which counts as a directory
  when ROOT/P is an existing directory on disk:
  - ignored, decided directly: `ignored P by SOURCE:LINE: TEXT`
  - ignored because of an ancestor: `ignored P via ANCESTOR/ by SOURCE:LINE: TEXT`
  - included by a negated rule: `included P by SOURCE:LINE: TEXT`
  - included with no deciding rule: `included P`

  where SOURCE is the rule's `source`, or `--exclude` for a global pattern, and TEXT is the
  rule's `text`. Exit status 0.
