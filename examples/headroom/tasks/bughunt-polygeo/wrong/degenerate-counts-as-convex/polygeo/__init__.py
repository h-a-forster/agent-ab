"""A small 2D polygon toolkit."""

from .bbox import BBox
from .clip import clip_convex, clip_to_box
from .locate import contains, count_inside, locate
from .polygon import Polygon
from .simplify import simplify, simplify_polygon
from .vec import cross, on_segment, point_segment_distance

__all__ = [
    "BBox", "clip_convex", "clip_to_box", "contains", "count_inside", "locate", "Polygon",
    "simplify", "simplify_polygon", "cross", "on_segment", "point_segment_distance",
]
