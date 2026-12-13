import unittest

from unitlib import (IncompatibleUnitsError, Quantity, UnknownUnitError, format_quantity,
                     parse_quantity, total)


class Conversion(unittest.TestCase):
    def test_to(self):
        self.assertAlmostEqual(Quantity(1, "mi").to("ft").value, 5280.0)
        self.assertAlmostEqual(Quantity(2.5, "h").to("min").value, 150.0)
        self.assertAlmostEqual(Quantity(1, "lb").to("g").value, 453.59237)

    def test_incompatible(self):
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "m").to("s")

    def test_unknown(self):
        with self.assertRaises(UnknownUnitError):
            Quantity(1, "furlong")


class Arithmetic(unittest.TestCase):
    def test_add_uses_left_unit(self):
        s = Quantity(1, "ft") + Quantity(12, "in")
        self.assertEqual(str(s.unit), "ft")
        self.assertAlmostEqual(s.value, 2.0)

    def test_add_incompatible(self):
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "m") + Quantity(1, "s")

    def test_scalar(self):
        self.assertEqual(str(Quantity(2, "m") * 3), "6.0 m")
        self.assertEqual(str(3 * Quantity(2, "m")), "6.0 m")
        self.assertEqual(str(Quantity(3, "m") / 2), "1.5 m")

    def test_compare(self):
        self.assertEqual(Quantity(1, "ft"), Quantity(12, "in"))
        self.assertLess(Quantity(1, "in"), Quantity(1, "ft"))
        self.assertNotEqual(Quantity(1, "m"), Quantity(1, "s"))

    def test_total(self):
        self.assertAlmostEqual(total([Quantity(1, "h"), Quantity(30, "min")]).value, 1.5)


class Text(unittest.TestCase):
    def test_parse_and_format(self):
        q = parse_quantity("  2.5 h ")
        self.assertEqual(str(q), "2.5 h")
        self.assertEqual(format_quantity(Quantity(1, "in"), digits=2, unit="m"), "0.03 m")
