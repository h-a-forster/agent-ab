import unittest

from unitlib import (LENGTH, MASS, TEMPERATURE, TIME, IncompatibleUnitsError, OffsetUnitError,
                     Quantity, Registry, UnitError, UnitParseError, UnknownUnitError,
                     format_quantity, parse_quantity, parse_unit, total)


def S(text):
    return str(parse_unit(text))


class ExistingBehaviour(unittest.TestCase):
    def test_to(self):
        self.assertAlmostEqual(Quantity(1, "mi").to("ft").value, 5280.0)
        self.assertAlmostEqual(Quantity(2.5, "h").to("min").value, 150.0)
        self.assertAlmostEqual(Quantity(1, "lb").to("g").value, 453.59237)

    def test_errors(self):
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "m").to("s")
        with self.assertRaises(UnknownUnitError):
            Quantity(1, "furlong")
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "m") + Quantity(1, "s")
        with self.assertRaises(TypeError):
            Quantity(True, "m")
        with self.assertRaises(TypeError):
            Quantity(1, "m") + 1

    def test_add_uses_left_unit(self):
        s = Quantity(1, "ft") + Quantity(12, "in")
        self.assertEqual(str(s.unit), "ft")
        self.assertAlmostEqual(s.value, 2.0)
        d = Quantity(1, "ft") - Quantity(6, "in")
        self.assertEqual(str(d.unit), "ft")
        self.assertAlmostEqual(d.value, 0.5)

    def test_scalar(self):
        self.assertEqual(str(Quantity(2, "m") * 3), "6.0 m")
        self.assertEqual(str(3 * Quantity(2, "m")), "6.0 m")
        self.assertEqual(str(Quantity(3, "m") / 2), "1.5 m")

    def test_compare(self):
        self.assertEqual(Quantity(1, "ft"), Quantity(12, "in"))
        self.assertLess(Quantity(1, "in"), Quantity(1, "ft"))
        self.assertNotEqual(Quantity(1, "m"), Quantity(1, "s"))
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "m") < Quantity(1, "s")
        with self.assertRaises(TypeError):
            hash(Quantity(1, "m"))

    def test_total_and_text(self):
        self.assertAlmostEqual(total([Quantity(1, "h"), Quantity(30, "min")]).value, 1.5)
        self.assertEqual(str(parse_quantity("  2.5 h ")), "2.5 h")
        self.assertEqual(format_quantity(Quantity(1, "in"), digits=2, unit="m"), "0.03 m")
        self.assertTrue(issubclass(UnitParseError, UnitError))
        self.assertTrue(issubclass(OffsetUnitError, UnitError))
        self.assertTrue(issubclass(UnitError, ValueError))


class Parsing(unittest.TestCase):
    def test_basic_compound(self):
        u = parse_unit("kg*m/s^2")
        self.assertEqual(str(u), "kg*m/s^2")
        self.assertEqual(u.symbol, "kg*m/s^2")
        self.assertEqual(u.dimension, MASS * LENGTH / TIME ** 2)
        self.assertAlmostEqual(u.scale, 1.0)

    def test_left_to_right(self):
        self.assertEqual(parse_unit("J/kg/K"), parse_unit("J*kg^-1*K^-1"))
        self.assertEqual(S("m/s*kg"), "kg*m/s")
        self.assertEqual(parse_unit("m/s*kg").dimension, MASS * LENGTH / TIME)
        self.assertEqual(S("m/s^2"), "m/s^2")
        self.assertEqual(S("s^-1"), "1/s")

    def test_whitespace(self):
        self.assertEqual(S("  kg * m / s ^ 2 "), "kg*m/s^2")
        self.assertEqual(S("\tm\t/\ts"), "m/s")

    def test_one(self):
        self.assertEqual(S("1"), "1")
        self.assertTrue(parse_unit("1").dimension.is_dimensionless)
        self.assertEqual(S("1/s"), "1/s")
        self.assertEqual(S("1 / s^2"), "1/s^2")
        self.assertEqual(S("1*m"), "m")

    def test_parse_errors(self):
        bad = ["", "   ", "m*", "/s", "*m", "m**2", "m//s", "m^", "m^0", "m^-0", "m^1.5",
               "(m)", "m*(s)", "k m", "m s", "2", "2*m", "m*1", "1^2", "m^2^3", "m+s", "m.s",
               "1m", "m^+2", "m^a"]
        for text in bad:
            with self.subTest(text=text):
                with self.assertRaises(UnitParseError):
                    parse_unit(text)
        with self.assertRaises(TypeError):
            parse_unit(3)

    def test_unknown(self):
        for text in ["furlong", "m/furlong", "kkm", "kft", "mkg", "kkg", "xm", "kdegC", "Kmin"]:
            with self.subTest(text=text):
                with self.assertRaises(UnknownUnitError):
                    parse_unit(text)

    def test_custom_registry(self):
        reg = Registry()
        reg.define("furlong", 201.168, LENGTH, si=True)
        reg.define("fortnight", 1209600.0, TIME)
        u = parse_unit("furlong/fortnight", reg)
        self.assertEqual(str(u), "furlong/fortnight")
        self.assertAlmostEqual(u.scale, 201.168 / 1209600.0)
        self.assertAlmostEqual(parse_unit("kfurlong", reg).scale, 201168.0)
        with self.assertRaises(UnknownUnitError):
            parse_unit("m", reg)
        with self.assertRaises(UnknownUnitError):
            parse_unit("kfortnight", reg)


class Prefixes(unittest.TestCase):
    def check(self, text, scale, dim):
        u = parse_unit(text)
        self.assertEqual(u.dimension, dim, text)
        self.assertTrue(abs(u.scale - scale) <= 1e-12 * scale, (text, u.scale, scale))

    def test_prefixed(self):
        self.check("km", 1e3, LENGTH)
        self.check("mg", 1e-6, MASS)
        self.check("Mg", 1e3, MASS)
        self.check("dam", 10.0, LENGTH)
        self.check("dm", 0.1, LENGTH)
        self.check("hm", 100.0, LENGTH)
        self.check("ns", 1e-9, TIME)
        self.check("fs", 1e-15, TIME)
        self.check("Ma", 31557600.0e6, TIME)
        self.check("kt", 1e6, MASS)
        self.check("mL", 1e-6, LENGTH ** 3)
        self.check("GW", 1e9, parse_unit("W").dimension)
        self.check("mK", 1e-3, TEMPERATURE)

    def test_registered_wins(self):
        self.check("Pa", 1.0, parse_unit("N/m^2").dimension)
        self.check("ft", 0.3048, LENGTH)
        self.check("min", 60.0, TIME)
        self.check("d", 86400.0, TIME)
        self.check("h", 3600.0, TIME)
        self.check("cd", 1.0, parse_unit("cd").dimension)
        self.assertNotEqual(parse_unit("cd").dimension, TIME)

    def test_prefix_and_exponent(self):
        self.check("km^2", 1e6, LENGTH ** 2)
        self.check("cm^3", 1e-6, LENGTH ** 3)
        self.check("1/ms", 1e3, TIME ** -1)
        self.assertEqual(S("km^2"), "km^2")

    def test_micro(self):
        for text in ["us", "\u00b5s", "\u03bcs"]:
            with self.subTest(text=text):
                u = parse_unit(text)
                self.assertEqual(str(u), "us")
                self.assertEqual(u, parse_unit("us"))
                self.assertAlmostEqual(u.scale, 1e-6)
        self.assertEqual(S("\u00b5m*\u03bcm"), "um^2")


class CanonicalText(unittest.TestCase):
    def test_merge_and_cancel(self):
        self.assertEqual(S("m*m"), "m^2")
        self.assertEqual(S("m/m"), "1")
        self.assertEqual(S("s*m/s"), "m")
        self.assertEqual(S("m^3/m^2"), "m")
        self.assertEqual(S("m^2/m^3"), "1/m")

    def test_no_merge_across_symbols(self):
        self.assertEqual(S("km*m"), "km*m")
        self.assertEqual(S("m*km"), "km*m")
        self.assertEqual(S("m/km"), "m/km")
        self.assertEqual(S("ms*s"), "ms*s")
        self.assertEqual(S("kg*g"), "g*kg")

    def test_ordering(self):
        self.assertEqual(S("K/W*m^2"), "m^2*K/W")
        self.assertEqual(S("W/K/m^2"), "W/m^2/K")
        self.assertEqual(S("J/kg/K"), "J/K/kg")
        self.assertEqual(S("s^-2*kg*m^2"), "m^2*kg/s^2")
        self.assertEqual(S("mol/s/A^3/m"), "mol/A^3/m/s")
        self.assertEqual(S("a*A*s^-1*m^-1"), "A*a/m/s")
        self.assertEqual(S("Hz^-1"), "1/Hz")

    def test_unit_operators(self):
        m, s, kg = parse_unit("m"), parse_unit("s"), parse_unit("kg")
        self.assertEqual(str(kg * m / s ** 2), "kg*m/s^2")
        self.assertEqual(kg * m / s ** 2, parse_unit("kg*m/s^2"))
        self.assertEqual(str(m ** 0), "1")
        self.assertEqual(str((m / s) ** -2), "s^2/m^2")
        self.assertEqual(str(m / m), "1")

    def test_equality_and_hash(self):
        a, b = parse_unit("m*s*kg"), parse_unit("kg * s * m")
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))
        self.assertEqual(len({a, b, parse_unit("s*m*kg")}), 1)
        self.assertNotEqual(parse_unit("N"), parse_unit("kg*m/s^2"))
        self.assertEqual(parse_unit("N").dimension, parse_unit("kg*m/s^2").dimension)
        self.assertNotEqual(parse_unit("km"), parse_unit("m"))


class QuantityArithmetic(unittest.TestCase):
    def test_product_and_quotient(self):
        self.assertEqual(str(Quantity(2, "km") * Quantity(3, "m")), "6.0 km*m")
        v = Quantity(10, "m") / Quantity(4, "s")
        self.assertEqual(str(v), "2.5 m/s")
        a = v / Quantity(2, "s")
        self.assertEqual(str(a), "1.25 m/s^2")
        f = Quantity(2, "kg") * a
        self.assertEqual(str(f), "2.5 kg*m/s^2")
        self.assertEqual(f, Quantity(2.5, "N"))
        self.assertEqual(str(Quantity(3, "m") / Quantity(3, "m")), "1.0")

    def test_number_over_quantity(self):
        self.assertEqual(str(2 / Quantity(4, "s")), "0.5 1/s")
        self.assertEqual(str(1 / Quantity(2, "m/s")), "0.5 s/m")

    def test_power(self):
        self.assertEqual(str(Quantity(3, "m") ** 2), "9.0 m^2")
        self.assertEqual(str(Quantity(2, "s") ** -1), "0.5 1/s")
        self.assertEqual(str(Quantity(5, "m") ** 0), "1.0")
        with self.assertRaises(TypeError):
            Quantity(3, "m") ** 0.5
        with self.assertRaises(TypeError):
            Quantity(3, "m") ** True

    def test_compound_conversion(self):
        self.assertAlmostEqual(Quantity(36, "km/h").to("m/s").value, 10.0)
        self.assertAlmostEqual(Quantity(1, "N").to("kg*m/s^2").value, 1.0)
        self.assertAlmostEqual(Quantity(1, "L").to("m^3").value, 1e-3)
        self.assertAlmostEqual(Quantity(1, "kW*h").to("MJ").value, 3.6)
        self.assertAlmostEqual(Quantity(1, "m").to(parse_unit("cm")).value, 100.0)
        r = Quantity(1, "m/km").to("1")
        self.assertAlmostEqual(r.value, 0.001)
        self.assertEqual(str(r), str(r.value))
        self.assertEqual(str(Quantity(1, "m/km")), "1.0 m/km")
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "m/s").to("m/s^2")
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "J").to("W")

    def test_compound_addition_and_compare(self):
        s = Quantity(1, "m/s") + Quantity(3.6, "km/h")
        self.assertEqual(str(s.unit), "m/s")
        self.assertAlmostEqual(s.value, 2.0)
        self.assertEqual(Quantity(1, "km/h"), Quantity(1 / 3.6, "m/s"))
        self.assertGreater(Quantity(1, "m/s"), Quantity(1, "km/h"))
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "m/s") + Quantity(1, "m")
        t = total([Quantity(1, "N"), Quantity(1, "kg*m/s^2")])
        self.assertEqual(str(t), "2.0 N")

    def test_to_base(self):
        q = Quantity(1, "kJ").to_base()
        self.assertEqual(str(q.unit), "m^2*kg/s^2")
        self.assertAlmostEqual(q.value, 1000.0)
        self.assertEqual(str(Quantity(3, "N").to_base()), "3.0 kg*m/s^2")
        v = Quantity(1, "V").to_base()
        self.assertEqual(str(v.unit), "m^2*kg/s^3/A")
        self.assertAlmostEqual(Quantity(2, "mg").to_base().value, 2e-6)
        self.assertEqual(str(Quantity(2, "mg").to_base().unit), "kg")
        r = Quantity(1, "m/km").to_base()
        self.assertAlmostEqual(r.value, 0.001)
        self.assertEqual(str(r), str(r.value))
        self.assertEqual(str(Quantity(1, "Hz").to_base().unit), "1/s")

    def test_parse_and_format_quantity(self):
        q = parse_quantity("9.81 m / s^2")
        self.assertEqual(str(q), "9.81 m/s^2")
        self.assertEqual(str(parse_quantity(" 3 ")), "3.0")
        self.assertEqual(str(parse_quantity("2 \u00b5s")), "2.0 us")
        with self.assertRaises(UnitParseError):
            parse_quantity("2 m*")
        with self.assertRaises(UnitError):
            parse_quantity("abc m")
        with self.assertRaises(UnitError):
            parse_quantity("")
        self.assertEqual(format_quantity(Quantity(36, "km/h"), digits=1, unit="m/s"), "10.0 m/s")
        self.assertEqual(format_quantity(Quantity(1, "m/km"), digits=3, unit="1"), "0.001")


class Temperatures(unittest.TestCase):
    def test_conversions(self):
        self.assertAlmostEqual(Quantity(100, "degC").to("degF").value, 212.0, places=9)
        self.assertAlmostEqual(Quantity(-40, "degC").to("degF").value, -40.0, places=9)
        self.assertAlmostEqual(Quantity(0, "degF").to("K").value, 255.37222222222223, places=9)
        self.assertAlmostEqual(Quantity(300, "K").to("degC").value, 26.85, places=9)
        self.assertAlmostEqual(Quantity(273150, "mK").to("degC").value, 0.0, places=9)
        self.assertAlmostEqual(Quantity(9, "delta_degF").to("delta_degC").value, 5.0, places=9)
        self.assertAlmostEqual(Quantity(9, "delta_degF").to("K").value, 5.0, places=9)
        self.assertEqual(Quantity(100, "degC"), Quantity(212, "degF"))
        self.assertLess(Quantity(0, "degC"), Quantity(33, "degF"))
        self.assertAlmostEqual(Quantity(20, "degC").to_base().value, 293.15, places=9)
        self.assertEqual(str(Quantity(20, "degC").to_base().unit), "K")

    def test_absolute_minus_absolute(self):
        d = Quantity(30, "degC") - Quantity(10, "degC")
        self.assertEqual(str(d.unit), "delta_degC")
        self.assertAlmostEqual(d.value, 20.0, places=9)
        e = Quantity(212, "degF") - Quantity(100, "degC")
        self.assertEqual(str(e.unit), "delta_degF")
        self.assertAlmostEqual(e.value, 0.0, places=9)
        f = Quantity(50, "degF") - Quantity(0, "degC")
        self.assertEqual(str(f.unit), "delta_degF")
        self.assertAlmostEqual(f.value, 18.0, places=9)
        with self.assertRaises(OffsetUnitError):
            Quantity(1, "degC") + Quantity(1, "degC")
        with self.assertRaises(OffsetUnitError):
            Quantity(1, "degC") + Quantity(1, "degF")

    def test_absolute_plus_difference(self):
        q = Quantity(20, "degC") + Quantity(5, "K")
        self.assertEqual(str(q.unit), "degC")
        self.assertAlmostEqual(q.value, 25.0, places=9)
        q = Quantity(10, "degC") + Quantity(9, "delta_degF")
        self.assertEqual(str(q.unit), "degC")
        self.assertAlmostEqual(q.value, 15.0, places=9)
        q = Quantity(50, "degF") - Quantity(5, "delta_degC")
        self.assertEqual(str(q.unit), "degF")
        self.assertAlmostEqual(q.value, 41.0, places=9)
        q = Quantity(20, "degC") + Quantity(500, "mK")
        self.assertAlmostEqual(q.value, 20.5, places=9)
        q = total([Quantity(20, "degC"), Quantity(1, "delta_degC"), Quantity(2, "K")])
        self.assertEqual(str(q.unit), "degC")
        self.assertAlmostEqual(q.value, 23.0, places=9)

    def test_difference_with_absolute_right(self):
        for left in [Quantity(5, "delta_degC"), Quantity(300, "K")]:
            with self.assertRaises(OffsetUnitError):
                left + Quantity(1, "degC")
            with self.assertRaises(OffsetUnitError):
                left - Quantity(1, "degF")
        s = Quantity(5, "delta_degC") + Quantity(9, "delta_degF")
        self.assertAlmostEqual(s.value, 10.0, places=9)
        self.assertEqual(str(Quantity(1, "K") + Quantity(1, "K")), "2.0 K")

    def test_incompatible_still_checked(self):
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "degC") + Quantity(1, "m")
        with self.assertRaises(IncompatibleUnitsError):
            Quantity(1, "degC").to("s")

    def test_no_compound_offsets(self):
        for text in ["degC/s", "J/degC", "degC^2", "1/degC", "degC*m", "degF*degF", "degC^-1"]:
            with self.subTest(text=text):
                with self.assertRaises(OffsetUnitError):
                    parse_unit(text)
        self.assertEqual(S("degC^1"), "degC")
        self.assertEqual(S("J/delta_degC"), "J/delta_degC")
        degc = parse_unit("degC")
        with self.assertRaises(OffsetUnitError):
            degc * parse_unit("s")
        with self.assertRaises(OffsetUnitError):
            parse_unit("J") / degc
        with self.assertRaises(OffsetUnitError):
            degc ** 2

    def test_no_offset_quantity_products(self):
        t = Quantity(20, "degC")
        ops = [lambda: t * 2, lambda: 2 * t, lambda: t / 2, lambda: 2 / t,
               lambda: t * Quantity(1, "s"), lambda: Quantity(1, "J") / t, lambda: t ** 2,
               lambda: t ** -1]
        for i, op in enumerate(ops):
            with self.subTest(i=i):
                with self.assertRaises(OffsetUnitError):
                    op()
        c = Quantity(4, "J") / Quantity(2, "delta_degC")
        self.assertEqual(str(c), "2.0 J/delta_degC")
        self.assertEqual(str(Quantity(3, "K") * 2), "6.0 K")
        self.assertEqual(str(Quantity(5, "degF") ** 1), "5.0 degF")

    def test_define_offset(self):
        reg = Registry()
        reg.define("degR", 5 / 9, TEMPERATURE)
        reg.define("degX", 1.0, TEMPERATURE, offset=100.0)
        with self.assertRaises(UnitError):
            reg.define("degY", 1.0, TEMPERATURE, offset=float("inf"))
        with self.assertRaises(OffsetUnitError):
            parse_unit("degX/degR", reg)


if __name__ == "__main__":
    unittest.main()
