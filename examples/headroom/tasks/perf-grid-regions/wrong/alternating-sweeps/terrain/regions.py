"""Region labelling for character maps.

See README.md for the rules.
"""

EMPTY = (".", " ")


def _same_terrain(a, b):
    if a.isalpha() and b.isalpha():
        return a.lower() == b.lower()
    return a == b


def _neighbours(grid, r, c):
    ch = grid[r][c]
    steps = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if ch.isupper():
        steps += [(-1, -1), (-1, 1), (1, -1), (1, 1)]
    for dr, dc in steps:
        nr, nc = r + dr, c + dc
        if 0 <= nr < len(grid) and 0 <= nc < len(grid[nr]):
            other = grid[nr][nc]
            if other in EMPTY or not _same_terrain(ch, other):
                continue
            if dr != 0 and dc != 0 and not other.isupper():
                continue  # diagonal links need both cells uppercase
            yield nr, nc


def label_regions(rows, min_size=1):
    """Label the connected regions of a character map.

    Returns (labels, regions): labels has one list of ints per row (same lengths as the
    rows); regions lists (char, size, (row, col)) for labels 1, 2, ...
    """
    if type(min_size) is not int or min_size < 1:
        raise ValueError("min_size must be an int >= 1")
    grid = [list(row) for row in rows]
    width = max((len(row) for row in grid), default=0)
    ids = {}
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch not in EMPTY:
                ids[(r, c)] = r * width + c
    # Precompute neighbour lists once, then relax with alternating forward/backward sweeps,
    # which propagates minimum ids in both directions per round.
    order = [cell for cell in ids]
    adjacency = {cell: list(_neighbours(grid, *cell)) for cell in order}
    changed = True
    forward = True
    while changed:
        changed = False
        for cell in (order if forward else reversed(order)):
            best = ids[cell]
            for other in adjacency[cell]:
                if ids[other] < best:
                    best = ids[other]
            if best < ids[cell]:
                ids[cell] = best
                changed = True
        forward = not forward
    members = {}
    for cell, region_id in ids.items():
        members.setdefault(region_id, []).append(cell)
    numbers = {}
    regions = []
    for region_id in sorted(members):
        cells = members[region_id]
        if len(cells) < min_size:
            continue
        first = min(cells)
        regions.append((grid[first[0]][first[1]], len(cells), first))
        numbers[region_id] = len(regions)
    labels = []
    for r, row in enumerate(grid):
        labels.append([numbers.get(ids.get((r, c)), 0) for c in range(len(row))])
    return labels, regions
