# terrain

Finds connected terrain regions on a character map (one string per row) for the level
editor's fill and statistics tools.

```python
from terrain import label_regions

labels, regions = label_regions(["aA.b", "B.Ab", ".B.."])
# labels  == [[1, 1, 0, 2], [3, 0, 1, 2], [0, 3, 0, 0]]
# regions == [("a", 3, (0, 0)), ("b", 2, (0, 3)), ("B", 2, (1, 0))]
```

## Rules

- `rows` is an iterable of strings; rows may have different lengths. A cell exists only
  where its row has a character; there is nothing beyond the end of a short row.
- `.` and space are empty. Every other character is terrain.
- Two terrain cells are the same terrain when both are letters (`str.isalpha`) and equal
  ignoring case (`a.lower() == b.lower()`), or when they are the same character.
- Cells of the same terrain are connected when they are orthogonal neighbours. Diagonal
  neighbours are connected only when both cells are uppercase (`str.isupper`). A region is a
  maximal connected set of cells.
- Regions are numbered 1, 2, ... in row-major order of their first cell (smallest row, then
  smallest column). A region with fewer than `min_size` cells is not numbered and its cells
  are labelled 0 (it does not use up a number). Empty cells are 0.
- Returns `(labels, regions)`. `labels` has one list per row with the same length as the
  row. `regions[k - 1]` is `(char, size, (row, col))` for region `k`: the character of its
  first cell, its number of cells and the first cell's position.
- `min_size` must be an `int` of at least 1 (not a `bool`), otherwise `ValueError`.

Run the tests with `python -m unittest discover -s tests -t .`.
