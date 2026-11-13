"""Simple polygons."""

import math

from .bbox import BBox
from .vec import as_point, cross, segment_distance_sq


class Polygon:
    __slots__ = ("_vertices", "_bbox")

    def __init__(self, vertices):
        pts = [as_point(p) for p in vertices]
        cleaned = []
        for p in pts:
            if not cleaned or cleaned[-1] != p:
                cleaned.append(p)
        while len(cleaned) > 1 and cleaned[-1] == cleaned[0]:
            cleaned.pop()
        if len(cleaned) < 3:
            raise ValueError("a polygon needs at least 3 distinct vertices")
        self._vertices = tuple(cleaned)
        self._bbox = None

    @property
    def vertices(self):
        return self._vertices

    def __len__(self):
        return len(self._vertices)

    def __iter__(self):
        return iter(self._vertices)

    def __eq__(self, other):
        if not isinstance(other, Polygon):
            return NotImplemented
        return self._vertices == other._vertices

    def __hash__(self):
        return hash(self._vertices)

    def __repr__(self):
        return f"Polygon({list(self._vertices)!r})"

    def edges(self):
        v = self._vertices
        n = len(v)
        for i in range(n):
            yield v[i], v[(i + 1) % n]

    # -- measures -------------------------------------------------------------

    def signed_area(self):
        total = 0
        for a, b in self.edges():
            total += a[0] * b[1] - b[0] * a[1]
        return total / 2

    def area(self):
        return abs(self.signed_area())

    def orientation(self):
        a = self.signed_area()
        if a > 0:
            return "ccw"
        if a < 0:
            return "cw"
        return "degenerate"

    def perimeter(self):
        return sum(math.hypot(float(b[0] - a[0]), float(b[1] - a[1])) for a, b in self.edges())

    def bbox(self):
        if self._bbox is None:
            xmin = ymin = float("inf")
            xmax = ymax = 0
            for x, y in self._vertices:
                xmin = min(xmin, x)
                ymin = min(ymin, y)
                xmax = max(xmax, x)
                ymax = max(ymax, y)
            self._bbox = BBox(xmin, ymin, xmax, ymax)
        return self._bbox

    def centroid(self):
        a = self.signed_area()
        if a == 0:
            raise ValueError("degenerate polygon has no centroid")
        cx = cy = 0
        for p, q in self.edges():
            f = p[0] * q[1] - q[0] * p[1]
            cx += (p[0] + q[0]) * f
            cy += (p[1] + q[1]) * f
        return (cx / (6 * abs(a)), cy / (6 * abs(a)))

    def is_convex(self):
        v = self._vertices
        n = len(v)
        sign = 0
        for i in range(n):
            c = cross(v[i], v[(i + 1) % n], v[(i + 2) % n])
            if c == 0:
                return False
            s = 1 if c > 0 else -1
            if sign == 0:
                sign = s
            elif s != sign:
                return False
        return sign != 0

    # -- transforms -----------------------------------------------------------

    def reversed(self):
        v = self._vertices
        return Polygon((v[0],) + tuple(reversed(v[1:])))

    def normalized(self):
        orient = self.orientation()
        if orient == "degenerate":
            raise ValueError("cannot normalise a degenerate polygon")
        poly = self if orient == "ccw" else self.reversed()
        v = poly.vertices
        start = min(range(len(v)), key=lambda i: (v[i][1], v[i][0]))
        return Polygon(v[start:] + v[:start])

    # -- queries --------------------------------------------------------------

    def distance_to_boundary(self, p):
        p = as_point(p)
        best = min(segment_distance_sq(p, a, b) for a, b in self.edges())
        return math.sqrt(best)

    def __contains__(self, p):
        from .locate import locate

        return locate(self, p) != "outside"
