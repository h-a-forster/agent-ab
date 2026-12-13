"""Point-in-polygon tests with explicit boundary handling."""

from .vec import as_point, on_segment


def locate(polygon, point):
    """Return "inside", "outside" or "boundary"."""
    p = as_point(point)
    x, y = p
    inside = False
    for (xa, ya), (xb, yb) in polygon.edges():
        if ya == yb:
            continue
        if (ya > y) != (yb > y):
            x_cross = xa + (y - ya) * (xb - xa) / (yb - ya)
            if x_cross > x:
                inside = not inside
    if inside:
        return "inside"
    for a, b in polygon.edges():
        if on_segment(p, a, b):
            return "boundary"
    return "outside"


def contains(polygon, point, include_boundary=True):
    where = locate(polygon, point)
    if where == "boundary":
        return include_boundary
    return where == "inside"


def count_inside(polygon, points, include_boundary=True):
    return sum(1 for p in points if contains(polygon, p, include_boundary))
