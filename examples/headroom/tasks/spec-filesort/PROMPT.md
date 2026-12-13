Implement the file-name ordering below in `filesort.py` (a stub now): `compare(a, b)` and
`sort_names(names)`. Follow the specification exactly; everything in it is checked. Standard
library only.

## Interface

```python
class SortError(ValueError): ...

def compare(a: str, b: str) -> int: ...          # -1, 0 or 1
def sort_names(names: list[str]) -> list[str]: ...
```

`compare(a, b)` is `-1` if `a` sorts before `b`, `1` if after, `0` only when `a == b`.
`sort_names` returns a new list sorted by `compare` (duplicates are kept). Both raise
`SortError` for an invalid name: not a `str`, empty, `"/"`, or containing `/` anywhere except as
a single final character. A name ending in `/` is a **directory**; otherwise it is a **file**.

## Definitions

Below, "lowercase" means mapping only `A`-`Z` to `a`-`z` (other characters unchanged), and
"digit" means only `0`-`9`.

- **Bare name**: the name without its trailing `/` (directories) and then without one leading
  `.` if it starts with `.`. A name whose original form starts with `.` is **hidden**.
- **Stem and extension** (files only): if the bare name contains a `.` at an index greater
  than 0, take the last such `.`; if the text after it is 1 to 5 characters, all ASCII letters
  or digits, that text is the extension and the text before the `.` is the stem. Otherwise the
  stem is the whole bare name and the extension is empty. Directories have no extension.
- **Chunks** of a string: its maximal runs of digits (number chunks) and maximal runs of
  non-digits (text chunks), in order.
- **Primary key** of a string: for each chunk in order, a number chunk contributes
  `(0, its integer value)`; a text chunk is lowercased and stripped of every space, `-`, `_` and
  `.`; if something is left it contributes `(1, that text)`, otherwise nothing. Two primary keys
  compare element by element; the first difference decides, numbers sort before text, numbers
  by value, text by plain string comparison; if one key is a prefix of the other, the shorter
  sorts first.

## Ordering

Compare by the following levels; the first level that differs decides.

1. **Group**: non-hidden directories, then hidden directories, then non-hidden files, then
   hidden files.
2. Primary key of the stem (for directories: of the bare name).
3. Primary key of the extension.
4. **Digit lengths**: the list of the lengths of all number chunks of the bare name, in order,
   compared element by element as integers, a prefix sorting first (so `a1` before `a01`).
5. The lowercased original names, by plain string comparison.
6. The original names, by plain string comparison (so `File` before `file`).

Example: `sort_names(["b.txt", "a10.txt", "a9.txt", "docs/", "A9.txt"])` is
`["docs/", "A9.txt", "a9.txt", "a10.txt", "b.txt"]`.
