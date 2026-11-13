`terrain.label_regions(rows, min_size=1)` (in `terrain/regions.py`) labels connected regions
by repeatedly relaxing cell ids until nothing changes. On maps with long winding corridors
that takes one pass per step of the corridor, and the level editor hangs.

Make it handle a 500 x 500 map whose terrain is one single spiral corridor (one cell wide,
about 125,000 cells long), followed by 200 more rows of noisy mixed terrain (rows of slightly
different lengths), with `min_size=3`, in under 10 seconds.

The output must stay identical to what the current implementation returns, for every input.
All the rules in `README.md` still hold, in particular:

- `.` and space are empty; letters are the same terrain when equal ignoring case
  (`a.lower() == b.lower()`, including non-ASCII letters), other characters only when equal;
- orthogonal neighbours of the same terrain connect; diagonal neighbours connect only when
  both cells are uppercase (`str.isupper`);
- ragged rows: a cell exists only where its row has a character;
- regions are numbered in row-major order of their first cell; regions smaller than
  `min_size` get 0 and do not use up a number; `regions[k - 1]` is `(char of the first cell,
  size, (row, col) of the first cell)`;
- `labels` keeps the exact row lengths; `rows` can be any iterable of strings;
- `ValueError` for a `min_size` that is not an `int >= 1` (`bool` included).

Keep the signature and return format. Standard library only.
