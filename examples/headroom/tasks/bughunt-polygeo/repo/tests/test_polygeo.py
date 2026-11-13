import unittest
from fractions import Fraction

from polygeo import (BBox, Polygon, clip_convex, clip_to_box, contains, count_inside, cross, locate,
                     on_segment, point_segment_distance, simplify, simplify_polygon)

SQUARE = [(0, 0), (4, 0), (4, 4), (0, 4)]


class PolygonTests(unittest.TestCase):
    def test_area_and_orientation(self):
        sq = Polygon(SQUARE)
        self.assertEqual(sq.signed_area(), 16)
        self.assertEqual(sq.orientation(), "ccw")
        self.assertEqual(sq.reversed().signed_area(), -16)
        self.assertEqual(sq.reversed().orientation(), "cw")

    def test_closed_ring_accepted(self):
        p = Polygon(SQUARE + [(0, 0)])
        self.assertEqual(len(p), 4)
        with self.assertRaises(ValueError):
            Polygon([(0, 0), (1, 1), (0, 0)])

    def test_perimeter(self):
        self.assertAlmostEqual(Polygon(SQUARE).perimeter(), 16.0)

    def test_centroid(self):
        self.assertEqual(Polygon(SQUARE).centroid(), (2, 2))
        tri = Polygon([(0, 0), (6, 0), (0, 3)])
        self.assertEqual(tri.centroid(), (2, 1))

    def test_convex(self):
        self.assertTrue(Polygon(SQUARE).is_convex())
        self.assertFalse(Polygon([(0, 0), (4, 0), (2, 1), (4, 4), (0, 4)]).is_convex())

    def test_normalized(self):
        p = Polygon([(4, 4), (4, 0), (0, 0), (0, 4)])
        self.assertEqual(p.normalized().vertices, Polygon(SQUARE).vertices)

    def test_bbox(self):
        p = Polygon([(1, 2), (5, 3), (2, 7)])
        self.assertEqual(p.bbox(), BBox(1, 2, 5, 7))


class LocateTests(unittest.TestCase):
    def test_square(self):
        sq = Polygon(SQUARE)
        self.assertEqual(locate(sq, (1, 1)), "inside")
        self.assertEqual(locate(sq, (5, 1)), "outside")
        self.assertEqual(locate(sq, (4, 1)), "boundary")
        self.assertEqual(locate(sq, (0, 0)), "boundary")

    def test_contains(self):
        sq = Polygon(SQUARE)
        self.assertTrue(contains(sq, (2, 4)))
        self.assertFalse(contains(sq, (2, 4), include_boundary=False))
        self.assertEqual(count_inside(sq, [(1, 1), (2, 4), (9, 9)]), 2)
        self.assertIn((1, 3), sq)

    def test_concave(self):
        u = Polygon([(0, 0), (6, 0), (6, 6), (4, 6), (4, 2), (2, 2), (2, 6), (0, 6)])
        self.assertEqual(locate(u, (3, 4)), "outside")
        self.assertEqual(locate(u, (1, 5)), "inside")
        self.assertEqual(locate(u, (3, 1)), "inside")


class BBoxTests(unittest.TestCase):
    def test_of(self):
        self.assertEqual(BBox.of([(3, 1), (1, 4), (2, 2)]), BBox(1, 1, 3, 4))
        with self.assertRaises(ValueError):
            BBox.of([])

    def test_touching(self):
        a = BBox(0, 0, 2, 2)
        b = BBox(2, 0, 3, 1)
        self.assertTrue(a.intersects(b))
        self.assertEqual(a.intersection(b), BBox(2, 0, 2, 1))
        self.assertIsNone(a.intersection(BBox(3, 3, 4, 4)))

    def test_union_expand(self):
        self.assertEqual(BBox(0, 0, 1, 1).union(BBox(2, -1, 3, 0)), BBox(0, -1, 3, 1))
        self.assertEqual(BBox(0, 0, 1, 1).expand(1), BBox(-1, -1, 2, 2))
        with self.assertRaises(ValueError):
            BBox(0, 0, 1, 1).expand(-1)


class ClipTests(unittest.TestCase):
    def test_clip_to_box(self):
        out = clip_to_box(Polygon(SQUARE), BBox(2, 2, 6, 6))
        self.assertEqual(out.area(), 4)
        self.assertEqual(set(out.vertices), {(2, 2), (4, 2), (4, 4), (2, 4)})

    def test_disjoint(self):
        self.assertIsNone(clip_to_box(Polygon(SQUARE), BBox(5, 5, 6, 6)))

    def test_clip_convex_triangle(self):
        tri = Polygon([(0, 0), (4, 0), (0, 4)])
        out = clip_convex(Polygon(SQUARE), tri)
        self.assertEqual(out.area(), 8)


class SimplifyTests(unittest.TestCase):
    def test_vec(self):
        self.assertEqual(cross((0, 0), (1, 0), (0, 1)), 1)
        self.assertTrue(on_segment((1, 1), (0, 0), (2, 2)))
        self.assertAlmostEqual(point_segment_distance((1, 3), (0, 0), (2, 0)), 3.0)

    def test_simplify_line(self):
        pts = [(0, 0), (1, Fraction(1, 10)), (2, -Fraction(1, 10)), (3, 5), (4, 6), (5, 7)]
        self.assertEqual(simplify(pts, 1), [(0, 0), (2, -Fraction(1, 10)), (3, 5), (5, 7)])
        self.assertEqual(simplify(pts, 100), [(0, 0), (5, 7)])

    def test_simplify_polygon(self):
        p = Polygon([(0, 0), (2, Fraction(1, 10)), (4, 0), (4, 4), (0, 4)])
        self.assertEqual(simplify_polygon(p, Fraction(1, 2)).vertices, Polygon(SQUARE).vertices)


if __name__ == "__main__":
    unittest.main()
