"""Point and segment primitives."""

import math
from fractions import Fraction


def as_number(value):
    if isinstance(value, bool):
        raise TypeError("booleans are not coordinates")
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, (Fraction, float)):
        return value
    raise TypeError(f"unsupported coordinate type {type(value).__name__}")


def as_point(p):
    x, y = p
    return (as_number(x), as_number(y))


def cross(o, a, b):
    """Cross product of (a - o) and (b - o); > 0 for a counter-clockwise turn."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def on_segment(p, a, b):
    """True when p lies on the closed segment a-b."""
    if cross(a, b, p) != 0:
        return False
    return (min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


def segment_distance_sq(p, a, b):
    """Squared distance from p to the closed segment a-b."""
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        ex = p[0] - a[0]
        ey = p[1] - a[1]
        return ex * ex + ey * ey
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_sq
    if t < 0:
        t = 0
    elif t > 1:
        t = 1
    ex = p[0] - (a[0] + t * dx)
    ey = p[1] - (a[1] + t * dy)
    return ex * ex + ey * ey


def point_segment_distance(p, a, b):
    p, a, b = as_point(p), as_point(a), as_point(b)
    return math.sqrt(segment_distance_sq(p, a, b))
