import unittest
from datetime import date, datetime

from timetable import Connection, Departure, TimetableError, connections, departures, parse

TEXT = """\
# Line 12 Harbour Express
NOTE a Mo-Fr except Hol
NOTE b Sa,Su,Hol
NOTE c Fr-Mo        # weekend nights
NOTE d daily except Su
TRIPS 101a 103b 0105 107ab 109c 111 113d 0099
Central Station  06:10        07:15  23:40  08:00  23:50        12:00/12:05  -      06:10
Market           06:18/06:20  -      23:52  -      24:10/24:12  -            09:00  -

Old Town Hall    -            07:30  00:05  08:20  00:30        12:30        09:10  06:40
Harbour          06:30        07:45  -      08:40  -            -            -      -
"""

MON, TUE, WED, FRI, SAT, SUN, MON2, TUE2 = (date(2024, 5, d) for d in (6, 7, 8, 10, 11, 12, 13, 14))


def at(d, h, m):
    return datetime(d.year, d.month, d.day, h, m)


def deps(stop, day, holidays=frozenset(), text=TEXT):
    return [(d.time, d.trip, d.destination) for d in departures(parse(text), stop, day, holidays)]


class Departures(unittest.TestCase):
    def test_weekday(self):
        self.assertEqual(deps("Central Station", MON), [
            (at(MON, 6, 10), 99, "Old Town Hall"), (at(MON, 6, 10), 101, "Harbour"),
            (at(MON, 12, 5), 111, "Old Town Hall"), (at(MON, 23, 40), 105, "Old Town Hall"),
            (at(MON, 23, 50), 109, "Old Town Hall")])
        self.assertEqual(deps("Central Station", WED)[-1], (at(WED, 23, 40), 105, "Old Town Hall"))

    def test_after_midnight_belongs_to_previous_service_day(self):
        self.assertEqual(deps("Market", SAT), [
            (at(SAT, 0, 12), 109, "Old Town Hall"), (at(SAT, 9, 0), 113, "Old Town Hall"),
            (at(SAT, 23, 52), 105, "Old Town Hall")])
        self.assertEqual(deps("Market", WED), [
            (at(WED, 6, 20), 101, "Harbour"), (at(WED, 9, 0), 113, "Old Town Hall"),
            (at(WED, 23, 52), 105, "Old Town Hall")])

    def test_last_stop_has_no_departure(self):
        self.assertEqual(deps("Old Town Hall", SUN), [(at(SUN, 7, 30), 103, "Harbour")])
        self.assertEqual(deps("Harbour", SUN), [])
        self.assertEqual(deps("Old Town Hall", MON), [])

    def test_holidays(self):
        hol = frozenset({MON2})
        self.assertEqual(deps("Central Station", MON2, hol), [
            (at(MON2, 6, 10), 99, "Old Town Hall"), (at(MON2, 7, 15), 103, "Harbour"),
            (at(MON2, 12, 5), 111, "Old Town Hall"), (at(MON2, 23, 40), 105, "Old Town Hall"),
            (at(MON2, 23, 50), 109, "Old Town Hall")])
        self.assertEqual(deps("Market", TUE2, hol), [
            (at(TUE2, 0, 12), 109, "Old Town Hall"), (at(TUE2, 6, 20), 101, "Harbour"),
            (at(TUE2, 9, 0), 113, "Old Town Hall"), (at(TUE2, 23, 52), 105, "Old Town Hall")])
        self.assertEqual(deps("Market", SUN, frozenset({SUN})),
                         [(at(SUN, 0, 12), 109, "Old Town Hall"), (at(SUN, 23, 52), 105, "Old Town Hall")])

    def test_holiday_on_weekday_without_hol_in_note(self):
        text = "NOTE x Tu\nNOTE y Hol\nTRIPS 1x 2y 3xy\nA 10:00 11:00 12:00\nB 10:10 11:10 12:10\n"
        self.assertEqual([t for _, t, _ in deps("A", TUE, frozenset({TUE}), text)], [1, 2, 3])
        self.assertEqual([t for _, t, _ in deps("A", TUE, text=text)], [1])
        self.assertEqual([t for _, t, _ in deps("A", WED, frozenset({WED}), text)], [2])

    def test_unknown_stop(self):
        with self.assertRaises(KeyError):
            departures(parse(TEXT), "Nowhere", MON)
        with self.assertRaises(KeyError):
            departures(parse(TEXT), "central station", MON)


class Days(unittest.TestCase):
    def runs(self, spec, day, holidays=frozenset()):
        text = f"NOTE q {spec}\nTRIPS 1q\nA 10:00\nB 10:10\n"
        return bool(departures(parse(text), "A", day, holidays))

    def test_specs(self):
        self.assertTrue(self.runs("Fr-Mo", MON))
        self.assertFalse(self.runs("Fr-Mo", TUE))
        self.assertTrue(self.runs("Fr-Mo", SUN))
        self.assertTrue(self.runs("Mo-Mo", MON))
        self.assertFalse(self.runs("Mo-Mo", TUE))
        self.assertTrue(self.runs("Tu,Th-Fr", FRI))
        self.assertFalse(self.runs("Tu,Th-Fr", WED))
        self.assertTrue(self.runs("daily", SUN))
        self.assertFalse(self.runs("daily except Sa-Su", SAT))
        self.assertFalse(self.runs("daily except Hol", WED, frozenset({WED})))
        self.assertTrue(self.runs("daily except Hol", WED, frozenset({TUE})))
        self.assertTrue(self.runs("Hol", WED, frozenset({WED})))
        self.assertFalse(self.runs("Hol", WED))
        self.assertFalse(self.runs("Hol except We", WED, frozenset({WED})))
        self.assertTrue(self.runs("Sa,Hol except Su", SAT))


class Rollover(unittest.TestCase):
    def test_explicit_and_implicit_hours(self):
        text = "TRIPS 1 2 3\nA 23:00 25:10 10:00\nB 22:00 01:20 10:00\nC 22:30/23:00 01:30 09:59\n"
        tt = parse(text)
        self.assertEqual(connections(tt, "A", "B", MON),
                         [Connection(3, at(MON, 10, 0), at(MON, 10, 0)),
                          Connection(2, at(TUE, 1, 10), at(TUE, 1, 20)),
                          Connection(1, at(MON, 23, 0), at(TUE, 22, 0))])
        self.assertEqual(connections(tt, "B", "C", MON)[1:], [Connection(3, at(MON, 10, 0), at(TUE, 9, 59)),
                                                              Connection(1, at(TUE, 22, 0), at(TUE, 22, 30))])
        self.assertEqual(deps("C", WED, text=text), [])
        self.assertEqual(deps("B", TUE, text=text), [(at(TUE, 1, 20), 2, "C"), (at(TUE, 10, 0), 3, "C"),
                                                      (at(TUE, 22, 0), 1, "C")])

    def test_trip_starting_after_midnight(self):
        text = "NOTE f Fr\nTRIPS 7f\nA 24:30\nB 24:40\n"
        self.assertEqual(deps("A", SAT, text=text), [(at(SAT, 0, 30), 7, "B")])
        self.assertEqual(deps("A", FRI, text=text), [])
        self.assertEqual(connections(parse(text), "A", "B", FRI), [Connection(7, at(SAT, 0, 30), at(SAT, 0, 40))])
        self.assertEqual(connections(parse(text), "A", "B", SAT), [])

    def test_cell_rollover_keeps_dwell(self):
        text = "TRIPS 1\nA 23:50\nB 23:40/23:55\nC 00:10\n"
        self.assertEqual(deps("B", TUE, text=text), [(at(TUE, 23, 55), 1, "C")])
        self.assertEqual(connections(parse(text), "A", "C", MON), [Connection(1, at(MON, 23, 50), at(WED, 0, 10))])


class Connections(unittest.TestCase):
    def test_basic(self):
        tt = parse(TEXT)
        self.assertEqual(connections(tt, "Central Station", "Old Town Hall", MON), [
            Connection(99, at(MON, 6, 10), at(MON, 6, 40)),
            Connection(111, at(MON, 12, 5), at(MON, 12, 30)),
            Connection(105, at(MON, 23, 40), at(TUE, 0, 5)),
            Connection(109, at(MON, 23, 50), at(TUE, 0, 30))])
        self.assertEqual(connections(tt, "Old Town Hall", "Central Station", MON), [])
        self.assertEqual(connections(tt, "Market", "Market", MON), [])

    def test_service_date_and_departure_time(self):
        tt = parse(TEXT)
        self.assertEqual(connections(tt, "Market", "Old Town Hall", SAT), [
            Connection(113, at(SAT, 9, 0), at(SAT, 9, 10)),
            Connection(105, at(SAT, 23, 52), at(SUN, 0, 5)),
            Connection(109, at(SUN, 0, 12), at(SUN, 0, 30))])

    def test_tie_breaks(self):
        tt = parse("TRIPS 5 3 4 6\nA 08:00 08:10 08:10 07:00\nB 08:30 08:30 08:30 08:29\n")
        self.assertEqual([c.trip for c in connections(tt, "A", "B", MON)], [6, 3, 4, 5])

    def test_unknown(self):
        with self.assertRaises(KeyError):
            connections(parse(TEXT), "Central Station", "Nowhere", MON)
        with self.assertRaises(KeyError):
            connections(parse(TEXT), "Nowhere", "Market", MON)


class ParseErrors(unittest.TestCase):
    def test_errors(self):
        bad = [
            "TRIPS 1\nNOTE a Mo\nA 10:00\nB 10:10",
            "TRIPS 1\nTRIPS 2\nA 10:00\nB 10:10",
            "NOTE a Mo\nA 10:00\nB 10:10",
            "TRIPS 1",
            "",
            "TRIPS\nA\nB",
            "NOTE A Mo\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE ab Mo\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a Mo\nNOTE a Tu\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a Mo except\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a Mo but Tu\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a Mo, Tu\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a Mon\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a Mo-Xx\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a Mo-Tu-We\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a hol\nTRIPS 1\nA 10:00\nB 10:10",
            "NOTE a\nTRIPS 1\nA 10:00\nB 10:10",
            "TRIPS 1z\nA 10:00\nB 10:10",
            "NOTE a Mo\nTRIPS 1aa\nA 10:00\nB 10:10",
            "NOTE a Mo\nTRIPS 1A\nA 10:00\nB 10:10",
            "NOTE a Mo\nTRIPS a1\nA 10:00\nB 10:10",
            "TRIPS 105 0105\nA 10:00 11:00\nB 10:10 11:10",
            "TRIPS 1 2\nA 10:00 11:00\n10:10 11:10",
            "TRIPS 1\nA 10:00\nA 10:10",
            "TRIPS 1\nA 6:10\nB 10:10",
            "TRIPS 1\nA 48:00\nB 10:10",
            "TRIPS 1\nA 12:60\nB 10:10",
            "TRIPS 1\nA 12:00/\nB 10:10",
            "TRIPS 1\nA 23:58/00:02\nB 00:10",
            "TRIPS 1 2\nA 10:00 -\nB 10:10 11:00",
            "TRIPS 1\nA 10:00\nB -",
        ]
        for text in bad:
            with self.assertRaises(TimetableError, msg=text):
                parse(text)

    def test_accepted_oddities(self):
        tt = parse("NOTE a Mo-Mo\nTRIPS 1a\nBus  Stop   7 10:00 # comment\nB 10:00/10:00\nUnused - \n")
        self.assertEqual(departures(tt, "Bus Stop 7", MON), [Departure(at(MON, 10, 0), 1, "B")])
        self.assertEqual(departures(tt, "Unused", MON), [])


if __name__ == "__main__":
    unittest.main()
