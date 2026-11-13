"""Region labelling for character maps.

See README.md for the rules.
"""

EMPTY = (".", " ")
_ORTHOGONAL = ((-1, 0), (1, 0), (0, -1), (0, 1))
_DIAGONAL = ((-1, -1), (-1, 1), (1, -1), (1, 1))


def label_regions(rows, min_size=1):
    """Label the connected regions of a character map.

    Returns (labels, regions): labels has one list of ints per row (same lengths as the
    rows); regions lists (char, size, (row, col)) for labels 1, 2, ...
    """
    if type(min_size) is not int or min_size < 1:
        raise ValueError("min_size must be an int >= 1")
    grid = [str(row) if isinstance(row, str) else "".join(row) for row in rows]
    height = len(grid)
    lengths = [len(row) for row in grid]
    # Terrain key per cell: lowercased letters, the character itself otherwise, None if empty.
    keys = [[None if ch in EMPTY else (ch.lower() if ch.isalpha() else ch) for ch in row]
            for row in grid]
    upper = [[ch.isupper() for ch in row] for row in grid]
    comp = [[0] * n for n in lengths]  # 0 = not visited; >0 temporary component index
    labels = [[0] * n for n in lengths]
    regions = []
    seen = 0
    for r in range(height):
        key_row = keys[r]
        for c in range(lengths[r]):
            key = key_row[c]
            if key is None or comp[r][c]:
                continue
            # (r, c) is the row-major first cell of a new region: flood it iteratively.
            comp[r][c] = 1
            cells = [(r, c)]
            stack = [(r, c)]
            while stack:
                cr, cc = stack.pop()
                steps = _ORTHOGONAL + _DIAGONAL if upper[cr][cc] else _ORTHOGONAL
                for dr, dc in steps:
                    nr = cr + dr
                    if nr < 0 or nr >= height:
                        continue
                    nc = cc + dc
                    if nc < 0 or nc >= lengths[nr]:
                        continue
                    if comp[nr][nc] or keys[nr][nc] != key:
                        continue
                    if dr and dc and not upper[nr][nc]:
                        continue
                    comp[nr][nc] = 1
                    cells.append((nr, nc))
                    stack.append((nr, nc))
            seen += 1
            if len(cells) >= min_size:
                regions.append((grid[r][c], len(cells), (r, c)))
                number = seen
                for cr, cc in cells:
                    labels[cr][cc] = number
    return labels, regions
