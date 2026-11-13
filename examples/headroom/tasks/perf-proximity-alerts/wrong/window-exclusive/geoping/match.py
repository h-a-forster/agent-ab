"""Proximity matching of location pings.

See README.md for the rules.
"""

from collections import deque


def _check_param(name, value):
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a non-negative int, got {value!r}")


def match_pings(pings, radius, window):
    """For each ping, find the closest earlier ping from another device.

    `pings` is an iterable of (ping_id, device, t, x, y) with int t, x, y, in
    non-decreasing t order. Returns one (ping_id, match_id, dist2) tuple per ping,
    in input order; match_id and dist2 are None when nothing matches.
    """
    _check_param("radius", radius)
    _check_param("window", window)
    pings = list(pings)
    for i in range(1, len(pings)):
        if pings[i][2] < pings[i - 1][2]:
            raise ValueError(f"ping {i} is earlier than the ping before it")
    limit = radius * radius
    size = radius if radius > 0 else 1
    cells = {}  # (cx, cy) -> deque of [t, j, device, x, y, consumed]
    out = []
    for i, (pid, device, t, x, y) in enumerate(pings):
        cx = x // size
        cy = y // size
        best_key = None
        best_entry = None
        oldest = t - window + 1
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                cell = cells.get((gx, gy))
                if cell is None:
                    continue
                while cell and (cell[0][0] < oldest or cell[0][5]):
                    cell.popleft()
                if not cell:
                    del cells[(gx, gy)]
                    continue
                for entry in cell:
                    if entry[5] or entry[2] == device:
                        continue
                    dx = x - entry[3]
                    dy = y - entry[4]
                    dist2 = dx * dx + dy * dy
                    if dist2 > limit:
                        continue
                    key = (dist2, -entry[0], -entry[1])
                    if best_key is None or key < best_key:
                        best_key = key
                        best_entry = entry
        if best_entry is None:
            out.append((pid, None, None))
        else:
            best_entry[5] = True
            out.append((pid, pings[best_entry[1]][0], best_key[0]))
        cell = cells.get((cx, cy))
        if cell is None:
            cell = cells[(cx, cy)] = deque()
        cell.append([t, i, device, x, y, False])
    return out
