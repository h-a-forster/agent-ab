"""Sutherland-Hodgman clipping against convex polygons."""

from .polygon import Polygon
from .vec import cross


def _intersect(p, q, a, b):
    """Intersection of segment p-q with the infinite line a-b."""
    cp = cross(a, b, p)
    cq = cross(a, b, q)
    t = cp / (cp - cq)
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def clip_convex(subject, clipper):
    if not clipper.is_convex():
        raise ValueError("clipper must be convex")
    ring = list(clipper.vertices)
    if clipper.orientation() == "cw":
        ring.reverse()
    output = list(subject.vertices)
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        if a == b or not output:
            continue
        current, output = output, []
        prev = current[-1]
        prev_in = cross(a, b, prev) >= 0
        for point in current:
            point_in = cross(a, b, point) >= 0
            if point_in:
                if not prev_in:
                    output.append(_intersect(prev, point, a, b))
                output.append(point)
            elif prev_in:
                output.append(_intersect(prev, point, a, b))
            prev, prev_in = point, point_in
    try:
        result = Polygon(output)
    except ValueError:
        return None
    if result.signed_area() == 0:
        return None
    return result


def clip_to_box(subject, box):
    if box.width == 0 or box.height == 0:
        return None
    return clip_convex(subject, Polygon(box.corners()))
