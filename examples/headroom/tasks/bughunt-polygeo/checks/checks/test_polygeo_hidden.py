import math
import unittest
from fractions import Fraction

from polygeo import (BBox, Polygon, clip_convex, clip_to_box, contains, count_inside, cross, locate,
                     on_segment, point_segment_distance, simplify, simplify_polygon)

F = Fraction
SQUARE = [(0, 0), (4, 0), (4, 4), (0, 4)]
DIAMOND = [(2, 0), (4, 2), (2, 4), (0, 2)]
# hexagon with a notch at (2, 3) on the left and a tip at (6, 3) on the right
ARROW = [(0, 0), (4, 0), (6, 3), (4, 6), (0, 6), (2, 3)]


def rotations(vertices):
    for k in range(len(vertices)):
        rot = vertices[k:] + vertices[:k]
        yield Polygon(rot)
        yield Polygon(rot).reversed()


class RayThroughVertex(unittest.TestCase):
    def test_diamond_reported_case(self):
        d = Polygon(DIAMOND)
        self.assertEqual(locate(d, (1, 2)), "inside")
        self.assertEqual(locate(d, (2, 2)), "inside")
        self.assertEqual(locate(d, (3, 2)), "inside")
        self.assertEqual(locate(d, (-1, 2)), "outside")
        self.assertEqual(locate(d, (5, 2)), "outside")

    def test_every_start_and_orientation(self):
        for poly in rotations(DIAMOND):
            self.assertEqual(locate(poly, (1, 2)), "inside", poly)
            self.assertEqual(locate(poly, (2, 1)), "inside", poly)
            self.assertEqual(locate(poly, (-3, 2)), "outside", poly)
        for poly in rotations(ARROW):
            self.assertEqual(locate(poly, (3, 3)), "inside", poly)
            self.assertEqual(locate(poly, (5, 3)), "inside", poly)
            self.assertEqual(locate(poly, (1, 3)), "outside", poly)
            self.assertEqual(locate(poly, (7, 3)), "outside", poly)
            self.assertEqual(locate(poly, (1, 1)), "inside", poly)

    def test_contains_and_count(self):
        d = Polygon(DIAMOND)
        self.assertTrue(contains(d, (1, 2)))
        self.assertTrue(contains(d, (1, 2), include_boundary=False))
        self.assertIn((3, 2), d)
        a = Polygon(ARROW)
        self.assertEqual(count_inside(a, [(3, 3), (5, 3), (1, 3), (6, 3), (2, 3)]), 4)
        self.assertEqual(count_inside(a, [(3, 3), (5, 3), (1, 3), (6, 3), (2, 3)], include_boundary=False), 2)

    def test_float_coordinates(self):
        d = Polygon([(2.0, 0.0), (4.0, 2.0), (2.0, 4.0), (0.0, 2.0)])
        self.assertEqual(locate(d, (1.0, 2.0)), "inside")
        self.assertEqual(locate(d, (0.5, 2.0)), "inside")

    def test_boundary_still_detected(self):
        a = Polygon(ARROW)
        for p in ARROW + [(2, 0), (5, F(3, 2)), (1, F(3, 2)), (2, 6)]:
            self.assertEqual(locate(a, p), "boundary", p)
        sq = Polygon(SQUARE)
        for p in [(2, 0), (2, 4), (0, 2), (4, 3), (4, 4)]:
            self.assertEqual(locate(sq, p), "boundary", p)
            self.assertEqual(locate(sq.reversed(), p), "boundary", p)
            self.assertFalse(contains(sq, p, include_boundary=False))
            self.assertIn(p, sq)


class NegativeBoxes(unittest.TestCase):
    def test_bbox_of_negative_points(self):
        self.assertEqual(BBox.of([(-5, -5), (-1, -2), (-3, -4)]), BBox(-5, -5, -1, -2))
        self.assertEqual(BBox.of([(1, -3), (4, -1), (2, -6)]), BBox(1, -6, 4, -1))
        self.assertEqual(BBox.of([(-7, 2), (-3, 9)]), BBox(-7, 2, -3, 9))
        self.assertEqual(BBox.of([(-2, -3)]), BBox(-2, -3, -2, -3))

    def test_bbox_of_iterables(self):
        pts = [(-1.5, -2.5), (-0.5, -0.25)]
        box = BBox.of(p for p in pts)
        self.assertEqual((box.xmin, box.ymin, box.xmax, box.ymax), (-1.5, -2.5, -0.5, -0.25))

    def test_polygon_bbox(self):
        p = Polygon([(-5, -5), (-1, -5), (-1, -2), (-5, -2)])
        self.assertEqual(p.bbox(), BBox(-5, -5, -1, -2))
        self.assertEqual(p.bbox().area, 12)
        q = Polygon([(3, -4), (8, -4), (8, -1)])
        self.assertEqual(q.bbox(), BBox(3, -4, 8, -1))
        self.assertEqual(q.bbox(), BBox.of(q.vertices))

    def test_box_relations_on_negative_data(self):
        a = BBox.of([(-4, -4), (-2, -2)])
        b = BBox.of([(-1, -1), (-3, -3)])
        self.assertTrue(a.intersects(b))
        self.assertEqual(a.intersection(b), BBox(-3, -3, -2, -2))
        self.assertFalse(a.contains_point((-1, -1)))


class CollinearConvex(unittest.TestCase):
    def test_collinear_vertices_allowed(self):
        p = Polygon([(0, 0), (2, 0), (4, 0), (4, 4), (0, 4)])
        self.assertTrue(p.is_convex())
        self.assertTrue(p.reversed().is_convex())
        self.assertTrue(Polygon([(0, 0), (4, 0), (4, 2), (4, 4), (2, 4), (0, 4)]).is_convex())

    def test_clip_with_collinear_clipper(self):
        clipper = Polygon([(0, 0), (2, 0), (4, 0), (4, 4), (0, 4)])
        out = clip_convex(Polygon([(2, 2), (6, 2), (6, 6), (2, 6)]), clipper)
        self.assertEqual(out.area(), 4)
        out = clip_convex(Polygon([(2, 2), (6, 2), (6, 6), (2, 6)]), clipper.reversed())
        self.assertEqual(out.area(), 4)

    def test_degenerate_never_convex(self):
        flat = Polygon([(0, 0), (1, 0), (2, 0)])
        self.assertFalse(flat.is_convex())
        with self.assertRaises(ValueError):
            clip_convex(Polygon(SQUARE), flat)

    def test_concave_still_rejected(self):
        concave = Polygon([(0, 0), (2, 0), (4, 0), (4, 4), (2, 1), (0, 4)])
        self.assertFalse(concave.is_convex())
        with self.assertRaises(ValueError):
            clip_convex(Polygon(SQUARE), concave)
        self.assertTrue(Polygon(SQUARE).reversed().is_convex())


class SegmentDistance(unittest.TestCase):
    def test_beyond_endpoints(self):
        self.assertEqual(point_segment_distance((12, 0), (0, 0), (10, 0)), 2.0)
        self.assertEqual(point_segment_distance((-3, 4), (0, 0), (10, 0)), 5.0)
        self.assertEqual(point_segment_distance((13, 4), (10, 0), (0, 0)), 5.0)
        self.assertEqual(point_segment_distance((5, 3), (0, 0), (10, 0)), 3.0)
        self.assertEqual(point_segment_distance((3, 4), (0, 0), (0, 0)), 5.0)

    def test_simplify_keeps_point_beyond_segment(self):
        pts = [(0, 0), (4, 0), (12, F(1, 2)), (10, 0)]
        self.assertEqual(simplify(pts, 1), [(0, 0), (12, F(1, 2)), (10, 0)])
        self.assertEqual(simplify(pts, 3), [(0, 0), (10, 0)])

    def test_distance_to_boundary(self):
        sq = Polygon(SQUARE)
        self.assertAlmostEqual(sq.distance_to_boundary((6, 7)), math.sqrt(13), places=12)
        self.assertAlmostEqual(sq.distance_to_boundary((-3, -4)), 5.0, places=12)
        self.assertEqual(sq.distance_to_boundary((1, 2)), 1.0)
        self.assertEqual(sq.distance_to_boundary((4, 1)), 0.0)

    def test_simplify_polygon_keeps_nub(self):
        p = Polygon([(0, 0), (5, -3), (10, 0), (5, 3), (-1, F(1, 2))])
        out = simplify_polygon(p, 1)
        self.assertEqual(out.vertices, p.vertices)
        out = simplify_polygon(p, 2)
        self.assertEqual(out.vertices, ((0, 0), (5, -3), (10, 0), (5, 3)))


class ClockwiseCentroid(unittest.TestCase):
    def test_square_both_orientations(self):
        self.assertEqual(Polygon([(0, 0), (0, 4), (4, 4), (4, 0)]).centroid(), (2, 2))
        self.assertEqual(Polygon(SQUARE).reversed().centroid(), (2, 2))

    def test_l_shape(self):
        ell = Polygon([(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)])
        self.assertEqual(ell.centroid(), (F(19, 14), F(19, 14)))
        self.assertEqual(ell.reversed().centroid(), (F(19, 14), F(19, 14)))

    def test_offset_triangle_cw(self):
        tri = Polygon([(10, -3), (13, 0), (16, -3)])
        self.assertEqual(tri.orientation(), "cw")
        self.assertEqual(tri.centroid(), (13, -2))

    def test_clip_result_centroid(self):
        out = clip_to_box(Polygon(SQUARE).reversed(), BBox(2, 2, 6, 6))
        self.assertEqual(out.orientation(), "cw")
        self.assertEqual(out.centroid(), (3, 3))

    def test_degenerate_raises(self):
        with self.assertRaises(ValueError):
            Polygon([(0, 0), (1, 1), (2, 2)]).centroid()


class Regression(unittest.TestCase):
    def test_areas(self):
        self.assertEqual(Polygon([(0, 0), (F(1, 2), 0), (0, F(1, 3))]).signed_area(), F(1, 12))
        self.assertEqual(Polygon([(0.0, 0.0), (0.0, 2.0), (3.0, 0.0)]).signed_area(), -3.0)
        self.assertEqual(Polygon([(0, 0), (1, 1), (2, 2)]).orientation(), "degenerate")
        self.assertEqual(Polygon(ARROW).area(), 24)

    def test_constructor_cleaning(self):
        p = Polygon([(0, 0), (4, 0), (4, 0), (4, 4), (0, 4), (0, 0), (0, 0)])
        self.assertEqual(p.vertices, ((0, 0), (4, 0), (4, 4), (0, 4)))
        with self.assertRaises(ValueError):
            Polygon([(1, 1), (1, 1), (2, 2), (1, 1)])

    def test_reversed_and_normalized(self):
        p = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)])
        self.assertEqual(p.reversed().vertices, ((0, 0), (0, 4), (4, 4), (4, 0)))
        tri = Polygon([(2, 3), (0, 0), (4, 0)])
        self.assertEqual(tri.normalized().vertices, ((0, 0), (4, 0), (2, 3)))
        cw = Polygon([(5, 1), (3, 1), (4, 5)])
        self.assertEqual(cw.normalized().vertices, ((3, 1), (5, 1), (4, 5)))
        self.assertNotEqual(tri, tri.normalized())
        with self.assertRaises(ValueError):
            Polygon([(0, 0), (1, 1), (2, 2)]).normalized()

    def test_perimeter(self):
        self.assertEqual(Polygon([(0, 0), (3, 0), (0, 4)]).perimeter(), 12.0)

    def test_bbox_rules(self):
        a = BBox(0, 0, 2, 2)
        self.assertTrue(a.intersects(BBox(2, 2, 3, 3)))
        self.assertEqual(a.intersection(BBox(2, 2, 3, 3)), BBox(2, 2, 2, 2))
        self.assertFalse(a.intersects(BBox(F(5, 2), 0, 3, 1)))
        self.assertTrue(a.contains_point((2, 0)))
        self.assertFalse(a.contains_point((2, F(-1, 100))))
        self.assertEqual((a.width, a.height, a.area), (2, 2, 4))
        with self.assertRaises(ValueError):
            BBox(1, 0, 0, 1)
        with self.assertRaises(ValueError):
            BBox.of(iter([]))

    def test_vec(self):
        self.assertEqual(cross((1, 1), (2, 1), (1, 2)), 1)
        self.assertTrue(on_segment((0, 0), (0, 0), (2, 2)))
        self.assertFalse(on_segment((3, 3), (0, 0), (2, 2)))
        self.assertTrue(on_segment((1, 1), (1, 1), (1, 1)))
        self.assertFalse(on_segment((1, 2), (1, 1), (1, 1)))

    def test_clip_rules(self):
        sq = Polygon(SQUARE)
        self.assertIsNone(clip_to_box(sq, BBox(1, 1, 1, 3)))
        self.assertIsNone(clip_to_box(sq, BBox(4, 0, 6, 4)))
        self.assertEqual(clip_to_box(sq, BBox(-1, -1, 9, 9)).area(), 16)
        u = Polygon([(0, 0), (6, 0), (6, 6), (4, 6), (4, 2), (2, 2), (2, 6), (0, 6)])
        self.assertEqual(clip_to_box(u, BBox(0, 3, 6, 5)).area(), 8)
        out = clip_to_box(Polygon(DIAMOND), BBox(-2, -2, 2, 6))
        self.assertEqual(out.area(), 4)
        self.assertEqual(set(out.vertices), {(2, 0), (2, 4), (0, 2)})

    def test_simplify_rules(self):
        self.assertEqual(simplify([(0, 0), (1, 1), (2, 1), (3, 0)], F(1, 2)), [(0, 0), (1, 1), (3, 0)])
        self.assertEqual(simplify([(0, 0), (1, 1), (2, 0)], 1), [(0, 0), (2, 0)])
        self.assertEqual(simplify([(0, 0), (1, 1), (2, 0)], F(99, 100)), [(0, 0), (1, 1), (2, 0)])
        self.assertEqual(simplify([(0, 0), (5, 5)], 0), [(0, 0), (5, 5)])
        with self.assertRaises(ValueError):
            simplify([(0, 0)], 1)
        with self.assertRaises(ValueError):
            simplify([(0, 0), (1, 1)], -1)
        out = simplify([[0, 0], [1, 5], [2, 0]], 1)
        self.assertTrue(all(isinstance(p, tuple) for p in out))

    def test_simplify_polygon_rules(self):
        p = Polygon([(0, 0), (2, F(1, 10)), (4, 0), (4, 4), (0, 4)])
        self.assertIsNone(simplify_polygon(Polygon([(0, 0), (4, 0), (4, F(1, 10))]), 1))
        self.assertEqual(simplify_polygon(p, 0).vertices, p.vertices)


if __name__ == "__main__":
    unittest.main()
