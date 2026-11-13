import unittest
from fractions import Fraction

from unitqty import (DimensionError, OffsetUnitError, ParseError, Quantity, UnitError, convert,
                     format_quantity, parse_quantity, parse_unit)


class ParsingTests(unittest.TestCase):
    def test_parse_speed(self):
        q = parse_quantity("3.5 km/h")
        self.assertEqual(q.value, Fraction(7, 2))
        self.assertEqual(str(q.unit), "km/h")

    def test_parse_compact_and_exponent(self):
        q = parse_quantity("  -1.5e3kg*m^2/s^2 ")
        self.assertEqual(q.value, -1500)
        self.assertEqual(str(q.unit), "kg*m^2/s^2")

    def test_left_to_right_division(self):
        self.assertEqual(str(parse_unit("kg/m/s")), "kg/m/s")
        self.assertEqual(parse_unit("kg/m/s"), parse_unit("kg / s / m"))

    def test_reciprocal(self):
        self.assertEqual(str(parse_unit("1/s")), "1/s")
        self.assertEqual(str(parse_unit("")), "")

    def test_prefixes(self):
        self.assertEqual(Quantity(1, "dam").to("m").value, 10)
        self.assertEqual(Quantity(3, "us").to("s").value, Fraction(3, 10 ** 6))
        self.assertEqual(Quantity(3, "µs"), Quantity(3, "us"))

    def test_errors(self):
        for bad in ("3 furlong", "abc", "3 m^0", "3 m/", "3 kmin"):
            with self.assertRaises(ParseError, msg=bad):
                parse_quantity(bad)
        self.assertTrue(issubclass(ParseError, UnitError))
        self.assertTrue(issubclass(UnitError, ValueError))


class ConversionTests(unittest.TestCase):
    def test_speed(self):
        self.assertEqual(parse_quantity("90 km/h").to("m/s"), Quantity(25, "m/s"))

    def test_imperial(self):
        self.assertEqual(Quantity(1, "mi").to("m").value, Fraction("1609.344"))
        self.assertEqual(convert(1, "lb", "g"), Fraction("453.59237"))

    def test_celsius_kelvin(self):
        self.assertEqual(Quantity(25, "degC").to("K").value, Fraction("298.15"))
        self.assertEqual(Quantity(0, "K").to("degC").value, Fraction("-273.15"))

    def test_fahrenheit_to_kelvin(self):
        self.assertEqual(Quantity(32, "degF").to("K").value, Fraction("273.15"))

    def test_dimension_mismatch(self):
        with self.assertRaises(DimensionError):
            Quantity(1, "m").to("s")


class ArithmeticTests(unittest.TestCase):
    def test_add_in_left_unit(self):
        total = Quantity(1, "km") + Quantity(250, "m")
        self.assertEqual(str(total), "1.25 km")

    def test_combine_same_symbol(self):
        self.assertEqual(str((Quantity(2, "m/s") * Quantity(3, "s")).unit), "m")
        self.assertEqual(str((Quantity(2, "km") * Quantity(3, "m")).unit), "km*m")

    def test_incompatible(self):
        with self.assertRaises(DimensionError):
            Quantity(1, "m") + Quantity(1, "s")
        self.assertFalse(Quantity(1, "m") == Quantity(1, "s"))

    def test_offset_arithmetic(self):
        with self.assertRaises(OffsetUnitError):
            Quantity(1, "degC") + Quantity(1, "degC")
        with self.assertRaises(OffsetUnitError):
            Quantity(1, "degF") * 2

    def test_compare(self):
        self.assertTrue(Quantity(1, "km") > Quantity(999, "m"))
        self.assertEqual(Quantity(1, "km"), Quantity(1000, "m"))

    def test_float(self):
        self.assertEqual(float(Quantity(3, "m") / Quantity(4, "m")), 0.75)
        with self.assertRaises(DimensionError):
            float(Quantity(1, "m"))


class FormattingTests(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(str(Quantity("2.50", "m")), "2.5 m")
        self.assertEqual(str(Quantity(1000, "")), "1000")

    def test_non_terminating(self):
        self.assertEqual(str(Quantity(Fraction(1, 3), "m")), "0.333333333 m")

    def test_digits(self):
        self.assertEqual(format_quantity(Quantity("2.346", "m"), 2), "2.35 m")
        self.assertEqual(format(Quantity(2, "m"), ".3f"), "2.000 m")
        self.assertEqual(format_quantity(Quantity("-0.001", "m"), 1), "0.0 m")

    def test_round(self):
        self.assertEqual(Quantity("2.71", "s").round(1), Quantity("2.7", "s"))


if __name__ == "__main__":
    unittest.main()
