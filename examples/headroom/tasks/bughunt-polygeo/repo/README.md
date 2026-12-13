# polygeo

A small 2D polygon toolkit: areas and orientation, bounding boxes, point location with explicit
boundary rules, convex clipping and Douglas-Peucker simplification.

```python
from polygeo import Polygon, locate, clip_to_box, BBox

square = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)])
square.area()                                # Fraction(16, 1)
locate(square, (4, 2))                       # 'boundary'
clip_to_box(square, BBox(2, 2, 6, 6)).area() # Fraction(4, 1)
```

Run the tests with `python -m unittest discover -s tests -t .`.

## Numbers and points

A point is any pair `(x, y)`. Coordinates may be `int`, `Fraction` or `float`; ints are stored
as `Fraction`, so with int/Fraction input every result except distances and perimeters is an
exact `Fraction`. Distances and perimeters are `float`. Points returned by the library are
tuples.

## `polygeo.vec`

* `cross(o, a, b)`: `(a - o) × (b - o)`; positive when `o → a → b` turns counter-clockwise.
* `on_segment(p, a, b)`: `True` when `p` lies on the closed segment `a`-`b` (endpoints
  included); a zero-length segment contains only its point.
* `point_segment_distance(p, a, b)`: Euclidean distance from `p` to the closest point of the
  closed segment `a`-`b` (not the infinite line): when the perpendicular foot falls outside the
  segment, the distance is to the nearer endpoint. A zero-length segment gives the distance to
  `a`.

## `BBox(xmin, ymin, xmax, ymax)`

An immutable axis-aligned box, closed on all sides. `ValueError` if `xmin > xmax` or
`ymin > ymax` (zero width or height is allowed). Fields `xmin`, `ymin`, `xmax`, `ymax`;
`width`, `height`, `area` properties.

* `BBox.of(points)`: the smallest box containing every point (any iterable of points, any
  signs); `ValueError` when empty.
* `contains_point(p)`: inclusive on all four sides.
* `intersects(other)`: `True` when the closed boxes share at least one point (touching edges or
  corners count).
* `intersection(other)`: the common box (possibly of zero width/height when they only touch) or
  `None` when they do not intersect.
* `union(other)`: smallest box containing both. `expand(margin)`: grow on every side by
  `margin` (a negative margin shrinks; `ValueError` if the box would invert).

## `Polygon(vertices)`

A simple polygon given by its vertices in order (either orientation). The constructor removes
consecutive duplicate vertices, including a last vertex equal to the first (so closed rings
are accepted), and raises `ValueError` if fewer than 3 vertices remain. `vertices` is a tuple
of tuples; `len(p)` and iteration go over the vertices. Two polygons are `==` when their
`vertices` are equal (same start and order).

* `signed_area()`: shoelace formula; positive for counter-clockwise, negative for clockwise,
  0 for degenerate polygons. `area()` is its absolute value.
* `orientation()`: `"ccw"`, `"cw"` or `"degenerate"` (signed area 0).
* `perimeter()`: sum of edge lengths, including the closing edge.
* `bbox()`: same as `BBox.of(self.vertices)`.
* `centroid()`: the area centroid `(cx, cy)` (shoelace centroid formula with the signed area),
  the same point whichever orientation the vertices are given in. `ValueError` for degenerate
  polygons.
* `is_convex()`: `True` when every non-zero cross product of consecutive edges
  (`cross(v[i], v[i+1], v[i+2])`, cyclically) has the same sign and at least one is non-zero.
  Collinear consecutive vertices (zero cross products) are allowed; a degenerate polygon is
  never convex.
* `reversed()`: same vertices in the opposite order, starting from the same first vertex
  (`[a, b, c, d]` becomes `[a, d, c, b]`).
* `normalized()`: counter-clockwise (reversed first if clockwise), rotated to start at the
  vertex with the smallest y, ties broken by smallest x. `ValueError` for degenerate polygons.
* `distance_to_boundary(p)`: smallest `point_segment_distance` from `p` to any edge (0 for
  points on the boundary; also defined for points inside or outside).
* `p in polygon` is `locate(polygon, p) != "outside"`.

## Point location

* `locate(polygon, point)` returns `"boundary"` when the point is on any edge (vertices
  included), otherwise `"inside"` or `"outside"` by the even-odd rule. The result depends only
  on the geometry: it is the same for both orientations, any starting vertex, and points whose
  horizontal or vertical line passes through vertices.
* `contains(polygon, point, include_boundary=True)`: inside, or on the boundary when
  `include_boundary` is true.
* `count_inside(polygon, points, include_boundary=True)`: how many of `points` `contains`
  accepts.

## Clipping

* `clip_convex(subject, clipper)`: Sutherland-Hodgman clipping of any simple `subject` polygon
  against a convex `clipper` polygon (either orientation; collinear vertices allowed). Points
  on a clipper edge count as inside. `ValueError` if `clipper.is_convex()` is false. The
  result is a `Polygon` (consecutive duplicates removed as by the constructor) or `None` when
  fewer than 3 vertices remain or the result has zero area.
* `clip_to_box(subject, box)`: `clip_convex` with the box as clipper; `None` for a box of zero
  width or height.

## Simplification

* `simplify(points, tolerance)`: Douglas-Peucker on an open polyline (a list of 2 or more
  points; `ValueError` for fewer, or for a negative tolerance). The first and last points are
  always kept. Between two kept points, the point with the largest `point_segment_distance` to
  the segment joining them (ties: the earliest) is kept when that distance is strictly greater
  than `tolerance`, and both halves are processed the same way. Returns a list of tuples in the
  original order.
* `simplify_polygon(polygon, tolerance)`: splits the ring at vertex 0 and the vertex farthest
  from vertex 0 (ties: the earliest), simplifies both chains with `simplify`, and joins them
  (vertex 0 first, original order). Returns a `Polygon`, or `None` when fewer than 3 vertices
  remain or the result has zero area.
