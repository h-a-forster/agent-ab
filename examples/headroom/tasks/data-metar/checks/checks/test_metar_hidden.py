import unittest
from datetime import date, datetime

from metar import Layer, MetarError, Wind, decode

RX = date(2024, 5, 10)


def dec(body, received=RX):
    return decode("EGLL 091250Z " + body, received)


def bad(test, body, received=RX):
    with test.assertRaises(MetarError, msg=body):
        decode("EGLL 091250Z " + body, received)


class Full(unittest.TestCase):
    def test_full_report(self):
        obs = decode("METAR KJFK 091251Z AUTO 31015G25KT 280V340 1 1/2SM -SHRA BR BKN008 OVC015CB "
                     "12/11 A2992 RMK AO2  SLP132=", RX)
        self.assertEqual(obs.station, "KJFK")
        self.assertEqual(obs.time, datetime(2024, 5, 9, 12, 51))
        self.assertEqual((obs.auto, obs.corrected), (True, False))
        self.assertEqual(obs.wind, Wind(310, 15, 25, (280, 340)))
        self.assertEqual(obs.visibility, 2414)
        self.assertEqual(obs.weather, ("-SHRA", "BR"))
        self.assertEqual(obs.clouds, (Layer("BKN", 800, None), Layer("OVC", 1500, "CB")))
        self.assertEqual((obs.ceiling, obs.temperature, obs.dew_point, obs.pressure), (800, 12, 11, 1013))
        self.assertEqual(obs.category, "IFR")
        self.assertEqual(obs.remarks, "RMK AO2 SLP132")

    def test_minimal(self):
        obs = decode("  SPECI LFPG 100000Z COR =  ", RX)
        self.assertEqual((obs.station, obs.time, obs.auto, obs.corrected), ("LFPG", datetime(2024, 5, 10), False, True))
        self.assertEqual((obs.wind, obs.visibility, obs.weather, obs.clouds, obs.ceiling, obs.temperature,
                          obs.dew_point, obs.pressure, obs.remarks, obs.category),
                         (None, None, (), (), None, None, None, None, None, "VFR"))

    def test_equals_sign(self):
        self.assertEqual(dec("Q1013=").pressure, 1013)
        self.assertEqual(dec("Q1013 =").pressure, 1013)
        bad(self, "Q1013==")
        bad(self, "Q1013 = =")


class Time(unittest.TestCase):
    def test_month_logic(self):
        self.assertEqual(decode("EGLL 311200Z", date(2024, 4, 1)).time, datetime(2024, 3, 31, 12, 0))
        self.assertEqual(decode("EGLL 311200Z", date(2024, 1, 5)).time, datetime(2023, 12, 31, 12, 0))
        self.assertEqual(decode("EGLL 050000Z", date(2024, 1, 5)).time, datetime(2024, 1, 5, 0, 0))
        self.assertEqual(decode("EGLL 292359Z", date(2024, 3, 2)).time, datetime(2024, 2, 29, 23, 59))
        for text, rx in [("EGLL 311200Z", date(2024, 3, 1)), ("EGLL 311200Z", date(2024, 5, 1)),
                         ("EGLL 291200Z", date(2023, 3, 28))]:
            with self.assertRaises(MetarError, msg=(text, rx)):
                decode(text, rx)

    def test_bad_times(self):
        for t in ["091260Z", "092400Z", "09125Z", "091250", "001250Z"]:
            with self.assertRaises(MetarError, msg=t):
                decode(f"EGLL {t}", RX)

    def test_required_order(self):
        for text in ["EGLL", "091250Z EGLL", "METAR 091250Z EGLL", "EGL 091250Z", "EGLL1 091250Z",
                     "EGLL 091250Z METAR", "EGLL 091250Z 24010KT AUTO", "egll 091250Z", ""]:
            with self.assertRaises(MetarError, msg=text):
                decode(text, RX)


class Winds(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(dec("00000KT").wind, Wind(0, 0, None, None))
        self.assertEqual(dec("36010KT").wind, Wind(360, 10, None, None))
        self.assertEqual(dec("VRB03KT").wind, Wind(None, 3, None, None))
        self.assertEqual(dec("VRB05G15KT").wind, Wind(None, 5, 15, None))
        self.assertEqual(dec("240105G120KT").wind, Wind(240, 105, 120, None))
        self.assertEqual(dec("05007MPS").wind, Wind(50, 14, None, None))
        self.assertEqual(dec("27010G15MPS").wind, Wind(270, 19, 29, None))
        self.assertEqual(dec("VRB02MPS").wind, Wind(None, 4, None, None))

    def test_errors(self):
        for w in ["00005KT", "00500KT", "37010KT", "24510KT", "24010G10KT", "24010G09KT", "2401KT", "24010KMH",
                  "24010G5KT", "24010KT 24010KT"]:
            bad(self, w)

    def test_variable(self):
        self.assertEqual(dec("24010KT 350V010").wind.variable, (350, 10))
        for body in ["24010KT 350V350", "24010KT 355V010", "24010KT 000V010", "350V010 9999",
                     "24010KT 9999 350V010", "24010KT 350V010 350V020"]:
            bad(self, body)


class Visibility(unittest.TestCase):
    def test_values(self):
        cases = {"9999": 10000, "0800": 800, "0000": 0, "1599": 1599, "CAVOK": 10000, "10SM": 16093,
                 "1/4SM": 402, "M1/4SM": 402, "2 1/2SM": 4023, "M1 1/2SM": 2414, "3/16SM": 302, "15SM": 24140}
        for tok, metres in cases.items():
            self.assertEqual(dec(tok).visibility, metres, tok)

    def test_errors(self):
        for body in ["3/2SM", "0/4SM", "1 3/2SM", "1 1/2", "1/0SM", "M 1/2SM", "1 M1/2SM", "100SM", "999",
                     "99999", "9999 9999", "CAVOK FEW040", "CAVOK RA", "CAVOK 9999"]:
            bad(self, body)

    def test_cavok_then_temperature(self):
        obs = dec("24010KT CAVOK 15/09 Q1013")
        self.assertEqual((obs.visibility, obs.clouds, obs.temperature, obs.category), (10000, (), 15, "VFR"))


class Weather(unittest.TestCase):
    def test_groups(self):
        self.assertEqual(dec("9999 TS +TSRA VCFG").weather, ("TS", "+TSRA", "VCFG"))
        self.assertEqual(dec("FZFG").weather, ("FZFG",))
        self.assertEqual(dec("RASNPL").weather, ("RASNPL",))
        self.assertEqual(dec("-DZ BR FEW010").weather, ("-DZ", "BR"))

    def test_errors(self):
        for body in ["RA SN BR FG", "VCSH", "RASNPLGR", "-", "+", "XX", "RA 9999", "SHRAX", "RA+"]:
            bad(self, body)


class Clouds(unittest.TestCase):
    def test_layers(self):
        obs = dec("FEW005 SCT008TCU BKN012 OVC020")
        self.assertEqual(obs.clouds, (Layer("FEW", 500, None), Layer("SCT", 800, "TCU"), Layer("BKN", 1200, None),
                                      Layer("OVC", 2000, None)))
        self.assertEqual(obs.ceiling, 1200)
        self.assertEqual(dec("FEW010 SCT250").ceiling, None)
        self.assertEqual(dec("VV002").clouds, (Layer("VV", 200, None),))
        self.assertEqual(dec("VV002").ceiling, 200)
        self.assertEqual(dec("SKC").clouds, ())
        self.assertEqual(dec("NCD 10/M01").temperature, 10)
        self.assertEqual(dec("OVC000").ceiling, 0)

    def test_errors(self):
        for body in ["FEW010 SCT020 BKN030 OVC040 OVC050", "SCT020 FEW010", "BKN020 BKN020", "VV002 OVC010",
                     "FEW010 VV020", "SKC FEW010", "FEW010 SKC", "BKN010CBX", "VV002CB", "BKN10", "SKC NSC"]:
            bad(self, body)


class TemperaturePressure(unittest.TestCase):
    def test_values(self):
        obs = dec("M05/M07 Q0998")
        self.assertEqual((obs.temperature, obs.dew_point, obs.pressure), (-5, -7, 998))
        obs = dec("M00/M01 A3001")
        self.assertEqual((obs.temperature, obs.dew_point, obs.pressure), (0, -1, 1016))
        obs = dec("15/")
        self.assertEqual((obs.temperature, obs.dew_point), (15, None))
        self.assertEqual(dec("05/05").dew_point, 5)

    def test_errors(self):
        for body in ["05/07", "M05/04", "5/03", "15/M", "Q998", "A29921", "Q1013 15/09", "15/09 15/09"]:
            bad(self, body)


class Remarks(unittest.TestCase):
    def test_remarks(self):
        self.assertEqual(dec("Q1013 NOSIG").remarks, "NOSIG")
        self.assertEqual(dec("9999 TEMPO 3000 RA").remarks, "TEMPO 3000 RA")
        self.assertEqual(dec("BECMG 24015KT").remarks, "BECMG 24015KT")
        self.assertEqual(dec("RMK").remarks, "RMK")
        self.assertEqual(dec("RMK whatever ?? 1/2").remarks, "RMK whatever ?? 1/2")
        self.assertEqual(dec("RMK x").wind, None)


class Category(unittest.TestCase):
    def test_boundaries(self):
        cases = {"1599": "LIFR", "1600": "IFR", "4799": "IFR", "4800": "MVFR", "8000": "MVFR", "8001": "VFR",
                 "9999 BKN004": "LIFR", "9999 BKN005": "IFR", "9999 OVC009": "IFR", "9999 BKN010": "MVFR",
                 "9999 BKN030": "MVFR", "9999 BKN031": "VFR", "9999 FEW001": "VFR", "9999 VV004": "LIFR",
                 "0800 BKN050": "LIFR", "6000 OVC005": "IFR", "FEW020": "VFR", "OVC031": "VFR", "5SM": "VFR",
                 "1SM": "IFR", "3SM": "MVFR", "1/2SM": "LIFR"}
        for body, cat in cases.items():
            self.assertEqual(dec(body).category, cat, body)


if __name__ == "__main__":
    unittest.main()
