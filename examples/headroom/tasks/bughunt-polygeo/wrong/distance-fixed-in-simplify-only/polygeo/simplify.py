"""Douglas-Peucker simplification."""

from .polygon import Polygon
from .vec import as_number, as_point


def segment_distance_sq(p, a, b):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_sq
    t = min(1, max(0, t))
    return (p[0] - a[0] - t * dx) ** 2 + (p[1] - a[1] - t * dy) ** 2


def _keep_mask(pts, tolerance_sq):
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        first, last = stack.pop()
        best_i = None
        best_d = None
        for i in range(first + 1, last):
            d = segment_distance_sq(pts[i], pts[first], pts[last])
            if best_d is None or d > best_d:
                best_i, best_d = i, d
        if best_i is not None and best_d > tolerance_sq:
            keep[best_i] = True
            stack.append((first, best_i))
            stack.append((best_i, last))
    return keep


def simplify(points, tolerance):
    pts = [as_point(p) for p in points]
    if len(pts) < 2:
        raise ValueError("a polyline needs at least 2 points")
    tolerance = as_number(tolerance)
    if tolerance < 0:
        raise ValueError("tolerance must be >= 0")
    keep = _keep_mask(pts, tolerance * tolerance)
    return [p for p, k in zip(pts, keep) if k]


def simplify_polygon(polygon, tolerance):
    v = list(polygon.vertices)
    origin = v[0]

    def dist_sq(p):
        return (p[0] - origin[0]) ** 2 + (p[1] - origin[1]) ** 2

    far = max(range(len(v)), key=lambda i: (dist_sq(v[i]), -i))
    first = simplify(v[:far + 1], tolerance)
    second = simplify(v[far:] + [v[0]], tolerance)
    ring = first[:-1] + second[:-1]
    try:
        result = Polygon(ring)
    except ValueError:
        return None
    if result.signed_area() == 0:
        return None
    return result
