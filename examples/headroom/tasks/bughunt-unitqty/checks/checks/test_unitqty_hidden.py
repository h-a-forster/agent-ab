import unittest
from fractions import Fraction

from unitqty import (Dimension, DimensionError, OffsetUnitError, ParseError, Quantity, Unit, UnitError,
                     convert, format_quantity, parse_quantity, parse_unit)

F = Fraction
Q = Quantity


class SymbolLookup(unittest.TestCase):
    def test_foot_is_a_length(self):
        self.assertEqual(parse_quantity("6 ft").to("in"), Q(72, "in"))
        self.assertEqual(parse_unit("ft").dimension, parse_unit("m").dimension)
        self.assertEqual(convert(10, "ft", "m"), F("3.048"))

    def test_pascal_is_a_pressure(self):
        self.assertEqual(parse_unit("Pa").dimension, parse_unit("N/m^2").dimension)
        self.assertEqual(Q(1, "kPa"), Q(1000, "Pa"))
        self.assertEqual(Q(2, "Pa").to("N/m^2").value, 2)
        self.assertEqual(Q(5, "Pa").to("mPa").value, 5000)

    def test_exact_symbol_in_expressions(self):
        q = parse_quantity("12 ft*lb")
        self.assertEqual(q.to("m*kg").value, 12 * F("0.3048") * F("0.45359237"))
        self.assertEqual(Q(3, "Pa*s").to("mPa*s").value, 3000)

    def test_prefixed_lookup_still_works(self):
        self.assertEqual(Q(1, "dam").to("m").value, 10)
        self.assertEqual(Q(1, "kt").to("kg").value, 10 ** 6)
        self.assertEqual(Q(1, "Ma").to("a").value, 10 ** 6)
        self.assertEqual(Q(1, "ms").to("s").value, F(1, 1000))
        self.assertEqual(Q(1, "mL").to("L").value, F(1, 1000))
        self.assertEqual(Q(2, "cd").to("cd").value, 2)
        self.assertEqual(Q(1, "fs").to("s").value, F(1, 10 ** 15))
        for bad in ("kmin", "kft", "mdegC", "Mh", "xm"):
            with self.assertRaises(ParseError, msg=bad):
                parse_unit(bad)


class OffsetConversion(unittest.TestCase):
    def test_celsius_to_fahrenheit(self):
        self.assertEqual(Q(100, "degC").to("degF"), Q(212, "degF"))
        self.assertEqual(Q(100, "degC").to("degF").value, 212)
        self.assertEqual(Q(-40, "degC").to("degF").value, -40)
        self.assertEqual(Q(0, "degC").to("degF").value, 32)

    def test_convert_function(self):
        self.assertEqual(convert(0, "K", "degF"), F("-459.67"))
        self.assertEqual(convert(F("373.15"), "K", "degF"), 212)
        self.assertEqual(convert(212, "degF", "degC"), 100)
        self.assertEqual(convert(50, "degF", "K"), F("283.15"))

    def test_comparisons_across_scales(self):
        self.assertTrue(Q(212, "degF") == Q(100, "degC"))
        self.assertTrue(Q(32, "degF") < Q(1, "degC"))
        self.assertTrue(Q(33, "degF") > Q(0, "degC"))
        self.assertTrue(Q(-459.67, "degF") == Q(0, "K"))

    def test_format_in_fahrenheit(self):
        self.assertEqual(format_quantity(Q(37, "degC"), 1, unit="degF"), "98.6 degF")
        self.assertEqual(format_quantity(Q(300, "K"), unit="degF"), "80.33 degF")

    def test_compound_temperature_units_have_no_offset(self):
        self.assertEqual(Q(9, "degF/min").to("degC/min").value, 5)
        self.assertEqual(Q(9, "degF/min").to("K/min").value, 5)
        self.assertEqual(Q(2, "degC/s").to("K/min").value, 120)
        self.assertEqual(Q(1, "degC^2").to("K^2").value, 1)
        rate = Q(9, "degF/min") * Q(2, "min")
        self.assertEqual(str(rate.unit), "degF")
        self.assertEqual(rate.value, 18)

    def test_offset_arithmetic_rejected(self):
        for op in (lambda: Q(1, "degC") - Q(1, "K"), lambda: Q(1, "K") + Q(1, "degF"),
                   lambda: Q(2, "degC") / 2, lambda: 2 * Q(2, "degF"), lambda: Q(2, "degC") ** 2,
                   lambda: Q(1, "degC") * Q(1, "m")):
            with self.assertRaises(OffsetUnitError):
                op()


class DimensionCancellation(unittest.TestCase):
    def distance(self):
        return Q(90, "km/h") * Q(20, "min")

    def test_to_after_cancellation(self):
        d = self.distance()
        self.assertEqual(str(d.unit), "km*min/h")
        self.assertEqual(d.to("km"), Q(30, "km"))
        self.assertEqual(d.to("m").value, 30000)

    def test_add_and_subtract(self):
        total = self.distance() + Q(1, "km")
        self.assertEqual(total.to("km").value, 31)
        self.assertEqual(str(total.unit), "km*min/h")
        self.assertEqual((Q(1, "km") + self.distance()), Q(31, "km"))
        self.assertEqual((Q(31, "km") - self.distance()).value, 1)

    def test_comparisons(self):
        self.assertTrue(self.distance() == Q(30, "km"))
        self.assertTrue(Q(30, "km") == self.distance())
        self.assertTrue(self.distance() < Q(31, "km"))
        self.assertTrue(self.distance() >= Q(30000, "m"))
        with self.assertRaises(DimensionError):
            self.distance() < Q(1, "s")

    def test_ratios_are_dimensionless(self):
        r = Q(1, "m") / Q(1, "ft")
        self.assertTrue(r.is_dimensionless())
        self.assertAlmostEqual(float(r), 1 / 0.3048, places=12)
        self.assertTrue(Q(1, "J/N/m").is_dimensionless())
        self.assertEqual(float(Q(2, "J/N/m")), 2.0)
        self.assertEqual(float(Q(1, "km/m")), 1000.0)
        self.assertTrue(parse_unit("Hz*s").dimension.is_dimensionless())

    def test_dimension_objects(self):
        a = parse_unit("km*min/h").dimension
        self.assertEqual(a, Dimension({"L": 1}))
        self.assertEqual(hash(a), hash(Dimension({"L": 1})))
        self.assertEqual(parse_unit("m").dimension * parse_unit("1/m").dimension, Dimension())
        self.assertTrue((Dimension({"L": 1}) / Dimension({"L": 1})).is_dimensionless())
        self.assertEqual(Dimension({"T": 1}) / Dimension({"T": 1, "L": -1}), Dimension({"L": 1}))

    def test_power_of_cancelled(self):
        area = (Q(1, "km/h") * Q(1, "h")) ** 2
        self.assertEqual(area.to("m^2").value, 10 ** 6)


class Rounding(unittest.TestCase):
    def test_format_positive_ties(self):
        self.assertEqual(format_quantity(parse_quantity("2.345 m"), 2), "2.35 m")
        self.assertEqual(format_quantity(Q("0.125", "kg"), 2), "0.13 kg")
        self.assertEqual(format_quantity(Q("2.5", "s"), 0), "3 s")
        self.assertEqual(format_quantity(Q("2.675", "m"), 2), "2.68 m")

    def test_format_negative_ties(self):
        self.assertEqual(format_quantity(Q("-2.345", "m"), 2), "-2.35 m")
        self.assertEqual(format_quantity(Q("-2.5", "m"), 0), "-3 m")
        self.assertEqual(format_quantity(Q("-0.5", "m"), 0), "-1 m")

    def test_round_method(self):
        self.assertEqual(Q("0.5", "m").round(), Q(1, "m"))
        self.assertEqual(Q("-2.5", "m").round().value, -3)
        self.assertEqual(Q("1.25", "m").round(1).value, F("1.3"))
        self.assertEqual(Q("-1.25", "m").round(1).value, F("-1.3"))
        self.assertEqual(str(Q("4.5", "km/h").round(0).unit), "km/h")

    def test_format_spec(self):
        self.assertEqual(format(Q("0.25", "kg"), ".1f"), "0.3 kg")
        self.assertEqual("{:.1f}".format(Q("-0.25", "kg")), "-0.3 kg")
        self.assertEqual(f"{Q('1.5', ''):.0f}", "2")

    def test_rounding_uses_exact_value(self):
        q = Q("123456789.0000000005", "m")
        self.assertEqual(format_quantity(q, 9), "123456789.000000001 m")
        self.assertEqual(q.round(9).value, F("123456789.000000001"))
        self.assertEqual(format_quantity(Q("0.0000000005", "m")), "0.0000000005 m")
        self.assertEqual(format_quantity(Q(F(1, 3) + F(5, 10 ** 10), "m"), 9), "0.333333334 m")

    def test_rounding_after_conversion(self):
        self.assertEqual(format_quantity(Q("1.25", "km"), 0, unit="dam"), "125 dam")
        self.assertEqual(format_quantity(Q(9, "m"), 1, unit="ft"), "29.5 ft")


class PrefixedPowers(unittest.TestCase):
    def test_square_kilometres(self):
        self.assertEqual(parse_quantity("2 km^2").to("m^2").value, 2 * 10 ** 6)
        self.assertEqual((Q(1, "km") * Q(1, "km")).to("m^2").value, 10 ** 6)
        self.assertEqual(Q(1, "km") ** 2, Q(10 ** 6, "m^2"))

    def test_negative_exponent_prefix(self):
        self.assertEqual(Q(1, "m/ms").to("m/s").value, 1000)
        self.assertEqual(Q(1, "1/ms"), Q(1, "kHz"))
        self.assertEqual(convert(1, "1/us", "Hz"), 10 ** 6)
        self.assertEqual(Q(5, "m/s").to("m/ms").value, F(1, 200))

    def test_cubic_centimetres(self):
        self.assertEqual(Q(1, "cm^3"), Q(1, "mL"))
        self.assertEqual(Q(1000, "cm^3").to("L").value, 1)
        self.assertTrue(Q(999, "cm^3") < Q(1, "L"))
        self.assertEqual(format_quantity(Q(3, "dm^3"), unit="L"), "3 L")

    def test_prefixed_unit_with_scale(self):
        self.assertEqual(Q(1, "kg/km^2").to("g/m^2").value, F(1, 1000))
        self.assertEqual(Q(1, "kL^2").to("m^6").value, 1)
        self.assertEqual(Q(1, "ha^-1").to("1/s").value, F(1, 100 * 31557600))


class Regression(unittest.TestCase):
    def test_unit_formatting(self):
        self.assertEqual(str(parse_unit("kg*m/s^2")), "kg*m/s^2")
        self.assertEqual(str(parse_unit("s^-1")), "1/s")
        self.assertEqual(str(parse_unit("m·m")), "m^2")
        self.assertEqual(str(parse_unit("m/s*kg")), "m*kg/s")
        self.assertEqual(str(parse_unit("1")), "")
        self.assertEqual(str(parse_unit("s/m^-2")), "s*m^2")

    def test_unit_equality_and_combination(self):
        self.assertEqual(parse_unit("m*s"), parse_unit("s*m"))
        self.assertNotEqual(parse_unit("km"), parse_unit("m"))
        self.assertEqual(str(parse_unit("km") * parse_unit("m")), "km*m")
        self.assertEqual(parse_unit("m/s") * parse_unit("s"), parse_unit("m"))
        self.assertEqual(str(parse_unit("m") / parse_unit("m")), "")
        self.assertIsInstance(parse_unit("m"), Unit)

    def test_parse_quantity_forms(self):
        self.assertEqual(parse_quantity(".5 m").value, F(1, 2))
        self.assertEqual(parse_quantity("+3").value, 3)
        self.assertTrue(parse_quantity("3").is_dimensionless())
        self.assertEqual(parse_quantity("2E-3 s").value, F(1, 500))
        self.assertEqual(Q(0.1, "m").value, F(1, 10))
        for bad in ("m 3", "3 m*", "3 *m", "3 m^x", "", "3 m^2^2"):
            with self.assertRaises(ParseError, msg=bad):
                parse_quantity(bad)

    def test_dimension_errors(self):
        with self.assertRaises(DimensionError):
            Q(1, "ft") - Q(1, "lb")
        with self.assertRaises(DimensionError):
            convert(1, "Pa", "J")
        with self.assertRaises(DimensionError):
            Q(1, "m") <= Q(1, "kg")
        self.assertFalse(Q(1, "m") == Q(1, "kg"))
        self.assertTrue(issubclass(DimensionError, UnitError))
        self.assertTrue(issubclass(OffsetUnitError, ValueError))

    def test_scalar_arithmetic(self):
        self.assertEqual(Q(3, "m") * 2, Q(6, "m"))
        self.assertEqual(2 * Q(3, "m"), Q(6, "m"))
        self.assertEqual(Q(3, "m") / F(1, 2), Q(6, "m"))
        inv = 4 / Q(2, "s")
        self.assertEqual(str(inv.unit), "1/s")
        self.assertEqual(inv.value, 2)
        self.assertEqual(abs(Q(-3, "m")), Q(3, "m"))
        self.assertEqual(-Q(3, "K"), Q(-3, "K"))
        with self.assertRaises(TypeError):
            hash(Q(1, "m"))

    def test_no_negative_zero(self):
        self.assertEqual(format_quantity(Q("-0.004", "m"), 2), "0.00 m")
        self.assertEqual(format_quantity(Q("-0.4", ""), 0), "0")
        self.assertEqual(str(Q(F(-1, 3 * 10 ** 10), "m")), "0 m")
        self.assertEqual(str(Q(0, "m")), "0 m")

    def test_digits_none_forms(self):
        self.assertEqual(str(Q("0.001", "m")), "0.001 m")
        self.assertEqual(str(Q(F(2, 3), "")), "0.666666667")
        self.assertEqual(str(Q(10 ** 21, "m")), "1000000000000000000000 m")
        self.assertEqual(str(Q(F(1, 8), "s")), "0.125 s")
        self.assertEqual(format(Q(F(1, 8), "s"), ""), "0.125 s")
        with self.assertRaises(ValueError):
            format(Q(1, "m"), "e")

    def test_add_result_in_left_unit(self):
        self.assertEqual(str(Q(1, "h") + Q(30, "min")), "1.5 h")
        self.assertEqual(str(Q(30, "min") + Q(1, "h")), "90 min")
        self.assertEqual(str(Q(1, "mi") - Q(1, "ft")), "0.999810606 mi")


if __name__ == "__main__":
    unittest.main()
