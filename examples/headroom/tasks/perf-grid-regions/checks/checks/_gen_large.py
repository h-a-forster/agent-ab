"""Deterministic large input for the timing test: a long spiral corridor plus noisy terrain."""

import random


def make_input(size=500, noise_rows=200, seed=3):
    rng = random.Random(seed)
    grid = [["."] * size for _ in range(size)]
    # One spiral corridor, one cell wide, with one-cell walls between its turns.
    r, c, dr, dc = 0, 0, 0, 1
    grid[0][0] = "x"

    def free(rr, cc):
        return 0 <= rr < size and 0 <= cc < size and grid[rr][cc] == "."

    def ok(rr, cc, ddr, ddc):
        nr, nc = rr + ddr, cc + ddc
        far_r, far_c = nr + ddr, nc + ddc
        far_ok = not (0 <= far_r < size and 0 <= far_c < size) or grid[far_r][far_c] == "."
        return free(nr, nc) and far_ok

    while True:
        if not ok(r, c, dr, dc):
            dr, dc = dc, -dr
            if not ok(r, c, dr, dc):
                break
        r, c = r + dr, c + dc
        grid[r][c] = "x"
    for row in grid:
        for c, ch in enumerate(row):
            if ch == "x":
                row[c] = rng.choice("xX")
    rows = ["".join(row) for row in grid]
    for _ in range(noise_rows):
        width = rng.randrange(size - 40, size + 1)
        rows.append("".join(rng.choice("aAbBcC1#. ") for _ in range(width)))
    return rows, 3
