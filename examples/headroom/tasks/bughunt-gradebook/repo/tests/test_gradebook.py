import unittest
from datetime import datetime, timedelta
from decimal import Decimal as D

from gradebook import (DEFAULT_SCALE, DuplicateName, Gradebook, GradingScale, InvalidValue, UnknownName,
                       class_report, export_csv, late_days)

DUE = datetime(2026, 3, 2, 23, 59)


def make_book():
    gb = Gradebook()
    gb.add_category("Homework", 40, drop_lowest=1)
    gb.add_category("Exams", 60)
    gb.add_assignment("HW1", "Homework", 10, due=DUE)
    gb.add_assignment("HW2", "Homework", 10, due=DUE + timedelta(days=7))
    gb.add_assignment("HW3", "Homework", 10, due=DUE + timedelta(days=14))
    gb.add_assignment("Midterm", "Exams", 100)
    gb.add_student("ana")
    gb.add_student("ben")
    return gb


class SetupTests(unittest.TestCase):
    def test_orders(self):
        gb = make_book()
        self.assertEqual(gb.categories, ["Homework", "Exams"])
        self.assertEqual(gb.category_assignments("Homework"), ["HW1", "HW2", "HW3"])
        self.assertEqual(gb.students, ["ana", "ben"])

    def test_errors(self):
        gb = make_book()
        with self.assertRaises(DuplicateName):
            gb.add_student("ana")
        with self.assertRaises(UnknownName):
            gb.record("zed", "HW1", 5)
        with self.assertRaises(InvalidValue):
            gb.record("ana", "HW1", 5.5)
        with self.assertRaises(InvalidValue):
            gb.add_category("Labs", 0)


class LatenessTests(unittest.TestCase):
    def test_late_days_basic(self):
        self.assertEqual(late_days(DUE, DUE), 0)
        self.assertEqual(late_days(DUE - timedelta(hours=3), DUE), 0)
        self.assertEqual(late_days(DUE + timedelta(hours=1), DUE), 1)
        self.assertEqual(late_days(DUE + timedelta(days=2), DUE), 2)
        self.assertEqual(late_days(None, DUE), 0)

    def test_penalty(self):
        gb = make_book()
        gb.record("ana", "HW1", 9, submitted=DUE + timedelta(hours=5))
        self.assertEqual(gb.effective_points("ana", "HW1"), D(8))
        gb.record("ana", "HW1", 9, submitted=DUE + timedelta(days=6))
        self.assertEqual(gb.effective_points("ana", "HW1"), D(0))


class CategoryTests(unittest.TestCase):
    def test_drop_lowest(self):
        gb = make_book()
        for name, pts in (("HW1", 6), ("HW2", 9), ("HW3", 8)):
            gb.record("ana", name, pts)
        self.assertEqual(gb.dropped("ana", "Homework"), ["HW1"])
        self.assertEqual(gb.category_percent("ana", "Homework"), D(85))

    def test_never_drop_only_score(self):
        gb = make_book()
        gb.record("ana", "HW2", 3)
        self.assertEqual(gb.dropped("ana", "Homework"), [])
        self.assertEqual(gb.category_percent("ana", "Homework"), D(30))

    def test_no_scores(self):
        gb = make_book()
        self.assertIsNone(gb.category_percent("ana", "Exams"))
        self.assertIsNone(gb.final_percent("ana"))
        self.assertIsNone(gb.letter("ana"))


class FinalTests(unittest.TestCase):
    def test_weighted(self):
        gb = make_book()
        for name, pts in (("HW1", 10), ("HW2", 9), ("HW3", 8)):
            gb.record("ana", name, pts)
        gb.record("ana", "Midterm", 80)
        # Homework 95 (HW3 dropped), Exams 80 -> 0.4*95 + 0.6*80 = 86
        self.assertEqual(gb.final_percent("ana"), D("86.00"))
        self.assertEqual(gb.letter("ana"), "B")

    def test_renormalised(self):
        gb = make_book()
        gb.record("ben", "Midterm", 91)
        self.assertEqual(gb.final_percent("ben"), D("91.00"))
        self.assertEqual(gb.letter("ben"), "A-")

    def test_scale(self):
        self.assertEqual(DEFAULT_SCALE.letter_for(90), "A-")
        self.assertEqual(DEFAULT_SCALE.letter_for("59.99"), "F")
        with self.assertRaises(InvalidValue):
            GradingScale([(50, "P"), (60, "Q"), (0, "F")])


class ReportTests(unittest.TestCase):
    def test_report_and_csv(self):
        gb = make_book()
        gb.record("ana", "Midterm", 95)
        gb.record("ben", "Midterm", 72)
        gb.record("ben", "HW1", 7)
        rep = class_report(gb)
        self.assertEqual([r[0] for r in rep["students"]], ["ana", "ben"])
        self.assertEqual(rep["distribution"]["A"], 1)
        self.assertEqual(export_csv(gb).splitlines()[0], "student,HW1,HW2,HW3,Midterm,final,letter")
        self.assertEqual(export_csv(gb).splitlines()[1], "ana,,,,95.00,95.00,A")


if __name__ == "__main__":
    unittest.main()
