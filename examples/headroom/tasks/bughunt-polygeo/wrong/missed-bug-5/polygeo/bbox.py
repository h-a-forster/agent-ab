"""Axis-aligned bounding boxes."""

from dataclasses import dataclass

from .vec import as_number, as_point


@dataclass(frozen=True)
class BBox:
    xmin: object
    ymin: object
    xmax: object
    ymax: object

    def __post_init__(self):
        for name in ("xmin", "ymin", "xmax", "ymax"):
            object.__setattr__(self, name, as_number(getattr(self, name)))
        if self.xmin > self.xmax or self.ymin > self.ymax:
            raise ValueError("inverted bounding box")

    @classmethod
    def of(cls, points):
        xmin = ymin = float("inf")
        xmax = ymax = float("-inf")
        seen = False
        for p in points:
            x, y = as_point(p)
            seen = True
            if x < xmin:
                xmin = x
            if y < ymin:
                ymin = y
            if x > xmax:
                xmax = x
            if y > ymax:
                ymax = y
        if not seen:
            raise ValueError("bounding box of no points")
        return cls(xmin, ymin, xmax, ymax)

    @property
    def width(self):
        return self.xmax - self.xmin

    @property
    def height(self):
        return self.ymax - self.ymin

    @property
    def area(self):
        return self.width * self.height

    def corners(self):
        """Counter-clockwise corners starting at (xmin, ymin)."""
        return [(self.xmin, self.ymin), (self.xmax, self.ymin),
                (self.xmax, self.ymax), (self.xmin, self.ymax)]

    def contains_point(self, p):
        x, y = as_point(p)
        return self.xmin <= x <= self.xmax and self.ymin <= y <= self.ymax

    def intersects(self, other):
        return (self.xmin <= other.xmax and other.xmin <= self.xmax
                and self.ymin <= other.ymax and other.ymin <= self.ymax)

    def intersection(self, other):
        if not self.intersects(other):
            return None
        return BBox(max(self.xmin, other.xmin), max(self.ymin, other.ymin),
                    min(self.xmax, other.xmax), min(self.ymax, other.ymax))

    def union(self, other):
        return BBox(min(self.xmin, other.xmin), min(self.ymin, other.ymin),
                    max(self.xmax, other.xmax), max(self.ymax, other.ymax))

    def expand(self, margin):
        margin = as_number(margin)
        return BBox(self.xmin - margin, self.ymin - margin, self.xmax + margin, self.ymax + margin)
