"""Proximity matching of location pings.

See README.md for the rules.
"""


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
    consumed = set()
    out = []
    for i, (pid, device, t, x, y) in enumerate(pings):
        best_key = None
        best_index = None
        for j in range(i - 1, -1, -1):
            _, other_device, other_t, other_x, other_y = pings[j]
            if t - other_t > window:
                break  # input is time-ordered: everything before is older still
            if j in consumed or other_device == device:
                continue
            dist2 = (x - other_x) ** 2 + (y - other_y) ** 2
            if dist2 > limit:
                continue
            # Closest first, then the most recent time, then the latest position in the input.
            key = (dist2, -other_t, -j)
            if best_key is None or key < best_key:
                best_key = key
                best_index = j
        if best_index is None:
            out.append((pid, None, None))
        else:
            consumed.add(best_index)
            out.append((pid, pings[best_index][0], best_key[0]))
    return out
