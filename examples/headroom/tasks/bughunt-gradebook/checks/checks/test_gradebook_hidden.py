import unittest
from datetime import datetime, timedelta
from decimal import Decimal as D

from gradebook import (DEFAULT_SCALE, DuplicateName, GradebookError, Gradebook, GradingScale, InvalidValue,
                       UnknownName, class_report, export_csv, late_days, round2)

DUE = datetime(2026, 3, 2, 23, 59)
H = timedelta(hours=1)
DAY = timedelta(days=1)
SEC = timedelta(seconds=1)


def late_book(**cat):
    gb = Gradebook()
    gb.add_category("Homework", 1, **cat)
    gb.add_assignment("HW1", "Homework", 10, due=DUE)
    gb.add_student("ana")
    return gb


def quiz_book(drop, quizzes):
    gb = Gradebook()
    gb.add_category("Quizzes", 1, drop_lowest=drop)
    for name, possible in quizzes:
        gb.add_assignment(name, "Quizzes", possible)
    gb.add_student("ana")
    return gb


def exam_book(*students):
    gb = Gradebook()
    gb.add_category("Exams", 1)
    gb.add_assignment("Final", "Exams", 1000)
    for s, pts in students:
        gb.add_student(s)
        if pts is not None:
            gb.record(s, "Final", pts)
    return gb


# ------------------------------------------------------------------ bug 1: lateness
class LateDaysSymptom(unittest.TestCase):
    def test_thirty_hours(self):
        self.assertEqual(late_days(DUE + 30 * H, DUE), 2)
        gb = late_book()
        gb.record("ana", "HW1", 9, submitted=DUE + 30 * H)
        self.assertEqual(gb.late_days("ana", "HW1"), 2)
        self.assertEqual(gb.effective_points("ana", "HW1"), D(7))

    def test_started_period_bounds(self):
        self.assertEqual(late_days(DUE + SEC, DUE), 1)
        self.assertEqual(late_days(DUE + DAY, DUE), 1)
        self.assertEqual(late_days(DUE + DAY + SEC, DUE), 2)
        self.assertEqual(late_days(DUE + 2 * DAY, DUE), 2)
        self.assertEqual(late_days(DUE + 2 * DAY + timedelta(microseconds=1), DUE), 3)
        self.assertEqual(late_days(DUE + 9 * DAY + 23 * H, DUE), 10)

    def test_not_late(self):
        self.assertEqual(late_days(DUE, DUE), 0)
        self.assertEqual(late_days(DUE - 3 * DAY, DUE), 0)
        self.assertEqual(late_days(None, DUE), 0)
        self.assertEqual(late_days(DUE + DAY, None), 0)

    def test_cutoff_after_max_days(self):
        gb = late_book()
        gb.record("ana", "HW1", 10, submitted=DUE + 5 * DAY)
        self.assertEqual(gb.effective_points("ana", "HW1"), D(5))
        gb.record("ana", "HW1", 10, submitted=DUE + 5 * DAY + 2 * H)
        self.assertEqual(gb.late_days("ana", "HW1"), 6)
        self.assertEqual(gb.effective_points("ana", "HW1"), D(0))

    def test_custom_penalty_and_floor(self):
        gb = late_book(late_penalty="12.5", max_late_days=3)
        gb.record("ana", "HW1", 6, submitted=DUE + DAY + H)
        self.assertEqual(gb.effective_points("ana", "HW1"), D("3.5"))
        gb.record("ana", "HW1", 2, submitted=DUE + 2 * DAY + H)
        self.assertEqual(gb.effective_points("ana", "HW1"), D(0))
        gb2 = late_book(max_late_days=0)
        gb2.record("ana", "HW1", 10, submitted=DUE + SEC)
        self.assertEqual(gb2.effective_points("ana", "HW1"), D(0))
        self.assertEqual(gb2.final_percent("ana"), D("0.00"))

    def test_flows_into_percent_and_csv(self):
        gb = late_book()
        gb.record("ana", "HW1", 9, submitted=DUE + 30 * H)
        self.assertEqual(gb.category_percent("ana", "Homework"), D(70))
        self.assertEqual(gb.final_percent("ana"), D("70.00"))
        self.assertEqual(export_csv(gb).splitlines()[1], "ana,7.00,70.00,C-")

    def test_gradebook_late_days_zero_cases(self):
        gb = late_book()
        self.assertEqual(gb.late_days("ana", "HW1"), 0)
        gb.record("ana", "HW1", None, submitted=DUE + 3 * DAY, excused=True)
        self.assertEqual(gb.late_days("ana", "HW1"), 0)
        self.assertIsNone(gb.effective_points("ana", "HW1"))


# ------------------------------------------------------------------ bug 2: drop by percentage
class DropByPercent(unittest.TestCase):
    def test_symptom(self):
        gb = quiz_book(1, [("Q1", 10), ("Q2", 20)])
        gb.record("ana", "Q1", 8)
        gb.record("ana", "Q2", 15)
        self.assertEqual(gb.dropped("ana", "Quizzes"), ["Q2"])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(80))
        self.assertEqual(gb.final_percent("ana"), D("80.00"))
        self.assertEqual(gb.letter("ana"), "B-")

    def test_percentage_after_late_penalty(self):
        gb = Gradebook()
        gb.add_category("Quizzes", 1, drop_lowest=1)
        gb.add_assignment("Q1", "Quizzes", 50, due=DUE)
        gb.add_assignment("Q2", "Quizzes", 5)
        gb.add_student("ana")
        gb.record("ana", "Q1", 40, submitted=DUE + 3 * H)   # 35/50 = 70%
        gb.record("ana", "Q2", 4)                          # 4/5 = 80%
        self.assertEqual(gb.dropped("ana", "Quizzes"), ["Q1"])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(80))

    def test_two_dropped_in_added_order(self):
        gb = quiz_book(2, [("Q1", 10), ("Q2", 40), ("Q3", 5), ("Q4", 20)])
        for name, pts in (("Q1", 6), ("Q2", 36), ("Q3", 2), ("Q4", 19)):
            gb.record("ana", name, pts)
        self.assertEqual(gb.dropped("ana", "Quizzes"), ["Q1", "Q3"])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(55) * 100 / D(60))

    def test_ties_drop_earlier(self):
        gb = quiz_book(1, [("Q1", 20), ("Q2", 10), ("Q3", 10)])
        gb.record("ana", "Q1", 10)
        gb.record("ana", "Q2", 5)
        gb.record("ana", "Q3", 9)
        self.assertEqual(gb.dropped("ana", "Quizzes"), ["Q1"])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(70))

    def test_never_all(self):
        gb = quiz_book(5, [("Q1", 10), ("Q2", 20), ("Q3", 10)])
        gb.record("ana", "Q1", 1)
        gb.record("ana", "Q2", 20)
        gb.record("ana", "Q3", 9)
        self.assertEqual(gb.dropped("ana", "Quizzes"), ["Q1", "Q3"])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(100))

    def test_extra_credit(self):
        gb = quiz_book(1, [("Q1", 10), ("Q2", 20)])
        gb.record("ana", "Q1", 12)
        gb.record("ana", "Q2", 19)
        self.assertEqual(gb.dropped("ana", "Quizzes"), ["Q2"])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(120))


# ------------------------------------------------------------------ bug 3: excused work
class ExcusedIgnored(unittest.TestCase):
    def book(self):
        gb = Gradebook()
        gb.add_category("Labs", 20)
        gb.add_category("Exams", 80)
        gb.add_assignment("L1", "Labs", 10)
        gb.add_assignment("E1", "Exams", 100)
        gb.add_student("ana")
        return gb

    def test_only_excused_category(self):
        gb = self.book()
        gb.record("ana", "L1", None, excused=True)
        gb.record("ana", "E1", 90)
        self.assertIsNone(gb.category_percent("ana", "Labs"))
        self.assertEqual(gb.final_percent("ana"), D("90.00"))
        self.assertEqual(gb.letter("ana"), "A-")
        rep = class_report(gb)
        self.assertEqual(rep["students"], [("ana", D("90.00"), "A-")])
        self.assertEqual(export_csv(gb).splitlines()[1], "ana,EX,90.00,90.00,A-")

    def test_all_excused_everywhere(self):
        gb = self.book()
        gb.record("ana", "L1", None, excused=True)
        gb.record("ana", "E1", None, excused=True)
        self.assertIsNone(gb.final_percent("ana"))
        self.assertIsNone(gb.letter("ana"))
        self.assertEqual(class_report(gb)["students"], [("ana", None, None)])
        self.assertIsNone(class_report(gb)["mean"])

    def test_excused_not_counted_for_drops(self):
        gb = quiz_book(2, [("Q1", 10), ("Q2", 10), ("Q3", 10)])
        gb.record("ana", "Q1", None, excused=True)
        gb.record("ana", "Q2", 5)
        gb.record("ana", "Q3", 9)
        self.assertEqual(gb.dropped("ana", "Quizzes"), ["Q2"])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(90))

    def test_excused_single_graded(self):
        gb = quiz_book(1, [("Q1", 10), ("Q2", 10)])
        gb.record("ana", "Q1", 3)
        gb.record("ana", "Q2", None, excused=True)
        self.assertEqual(gb.dropped("ana", "Quizzes"), [])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(30))

    def test_unrecorded_ignored(self):
        gb = quiz_book(1, [("Q1", 10), ("Q2", 10), ("Q3", 10)])
        gb.record("ana", "Q2", 4)
        self.assertEqual(gb.dropped("ana", "Quizzes"), [])
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(40))

    def test_unexcusing_by_rerecording(self):
        gb = self.book()
        gb.record("ana", "L1", None, excused=True)
        gb.record("ana", "E1", 90)
        gb.record("ana", "L1", 5)
        self.assertEqual(gb.final_percent("ana"), D("82.00"))


# ------------------------------------------------------------------ bug 4: half-up rounding
class RoundHalfUp(unittest.TestCase):
    def test_final_percent(self):
        gb = exam_book(("ana", "866.65"))
        self.assertEqual(gb.final_percent("ana"), D("86.67"))
        gb.record("ana", "Final", "866.75")
        self.assertEqual(gb.final_percent("ana"), D("86.68"))
        gb.record("ana", "Final", "866.649")
        self.assertEqual(gb.final_percent("ana"), D("86.66"))

    def test_round2(self):
        self.assertEqual(round2(D("2.675")), D("2.68"))
        self.assertEqual(round2(D("2.665")), D("2.67"))
        self.assertEqual(round2(D("0.125")), D("0.13"))
        self.assertEqual(round2(D("3.14159")), D("3.14"))

    def test_report_mean_median(self):
        gb = exam_book(("ana", "800"), ("ben", "802.5"))
        rep = class_report(gb)
        self.assertEqual(rep["mean"], D("80.13"))
        self.assertEqual(rep["median"], D("80.13"))

    def test_csv_cells(self):
        gb = late_book()
        gb.record("ana", "HW1", "7.125")
        self.assertEqual(export_csv(gb).splitlines()[1], "ana,7.13,71.25,C-")
        gb.record("ana", "HW1", "8.665")
        self.assertEqual(export_csv(gb).splitlines()[1], "ana,8.67,86.65,B")


# ------------------------------------------------------------------ bug 5: letter from rounded percent
class LetterFromRounded(unittest.TestCase):
    def test_symptom(self):
        gb = exam_book(("ana", "899.96"))
        self.assertEqual(gb.final_percent("ana"), D("90.00"))
        self.assertEqual(gb.letter("ana"), "A-")

    def test_below_boundary_stays(self):
        gb = exam_book(("ana", "899.94"))
        self.assertEqual(gb.final_percent("ana"), D("89.99"))
        self.assertEqual(gb.letter("ana"), "B+")

    def test_half_rounds_up_into_grade(self):
        gb = exam_book(("ana", "869.95"))
        self.assertEqual(gb.final_percent("ana"), D("87.00"))
        self.assertEqual(gb.letter("ana"), "B+")

    def test_report_and_csv(self):
        gb = exam_book(("ana", "899.96"), ("ben", "929.95"), ("cy", "599.97"))
        rep = class_report(gb)
        self.assertEqual(rep["students"], [("ben", D("93.00"), "A"), ("ana", D("90.00"), "A-"),
                                           ("cy", D("60.00"), "D-")])
        dist = rep["distribution"]
        self.assertEqual(dist["A"], 1)
        self.assertEqual(dist["A-"], 1)
        self.assertEqual(dist["D-"], 1)
        self.assertEqual(dist["B+"], 0)
        self.assertEqual(dist["F"], 0)
        lines = export_csv(gb).splitlines()
        self.assertEqual(lines[1], "ana,899.96,90.00,A-")
        self.assertEqual(lines[3], "cy,599.97,60.00,D-")


# ------------------------------------------------------------------ regression
class Regression(unittest.TestCase):
    def test_weighted_and_renormalised(self):
        gb = Gradebook()
        gb.add_category("Homework", "25")
        gb.add_category("Exams", "75")
        gb.add_category("Project", "10")
        gb.add_assignment("HW1", "Homework", 10)
        gb.add_assignment("E1", "Exams", 100)
        gb.add_assignment("P1", "Project", 50)
        gb.add_student("ana")
        gb.record("ana", "HW1", 8)
        gb.record("ana", "E1", 90)
        self.assertEqual(gb.final_percent("ana"), D("87.50"))
        gb.record("ana", "P1", 25)
        # (25*80 + 75*90 + 10*50) / 110 = 84.0909...
        self.assertEqual(gb.final_percent("ana"), D("84.09"))
        self.assertEqual(gb.letter("ana"), "B")

    def test_category_percent_exact(self):
        gb = quiz_book(0, [("Q1", 3)])
        gb.record("ana", "Q1", 2)
        self.assertEqual(gb.category_percent("ana", "Quizzes"), D(200) / D(3))
        self.assertEqual(gb.final_percent("ana"), D("66.67"))
        self.assertEqual(gb.letter("ana"), "D")

    def test_record_replace_and_clear(self):
        gb = quiz_book(0, [("Q1", 10)])
        gb.record("ana", "Q1", 4)
        gb.record("ana", "Q1", 6)
        self.assertEqual(gb.final_percent("ana"), D("60.00"))
        gb.clear("ana", "Q1")
        self.assertIsNone(gb.final_percent("ana"))
        with self.assertRaises(UnknownName):
            gb.clear("ana", "Q1")

    def test_errors(self):
        gb = quiz_book(0, [("Q1", 10)])
        for call in (lambda: gb.record("ana", "Q1", 2.5), lambda: gb.record("ana", "Q1", -1),
                     lambda: gb.record("ana", "Q1", 3, excused=True), lambda: gb.add_assignment("Q2", "Quizzes", 0),
                     lambda: gb.add_category("X", 1, drop_lowest=-1), lambda: gb.add_category("Y", 1, late_penalty=101)):
            with self.assertRaises(InvalidValue):
                call()
        with self.assertRaises(UnknownName):
            gb.add_assignment("Q9", "Nope", 10)
        with self.assertRaises(UnknownName):
            gb.final_percent("zed")
        with self.assertRaises(DuplicateName):
            gb.add_assignment("Q1", "Quizzes", 10)
        self.assertTrue(issubclass(UnknownName, KeyError))
        self.assertTrue(issubclass(InvalidValue, GradebookError))
        self.assertEqual(gb.category_assignments("Quizzes"), ["Q1"])

    def test_scale(self):
        self.assertEqual(DEFAULT_SCALE.letter_for(93), "A")
        self.assertEqual(DEFAULT_SCALE.letter_for("92.99"), "A-")
        self.assertEqual(DEFAULT_SCALE.letter_for(0), "F")
        self.assertEqual(DEFAULT_SCALE.letter_for(105), "A")
        with self.assertRaises(InvalidValue):
            DEFAULT_SCALE.letter_for(-1)
        with self.assertRaises(InvalidValue):
            GradingScale([(50, "P"), (10, "F")])
        with self.assertRaises(InvalidValue):
            GradingScale([(50, "P"), (0, "P")])
        scale = GradingScale([("50", "Pass"), (0, "Fail")])
        self.assertEqual(scale.letters, ["Pass", "Fail"])
        gb = Gradebook(scale)
        gb.add_category("C", 1)
        gb.add_assignment("A", "C", 1000)
        gb.add_student("ana")
        gb.record("ana", "A", "500")
        self.assertEqual(gb.letter("ana"), "Pass")
        self.assertEqual(class_report(gb)["distribution"], {"Pass": 1, "Fail": 0})

    def test_report_order_and_shape(self):
        gb = exam_book(("dee", "700"), ("ana", "850"), ("cy", None), ("ben", "850"), ("al", None))
        rep = class_report(gb)
        self.assertEqual(rep["students"], [("ana", D("85.00"), "B"), ("ben", D("85.00"), "B"),
                                           ("dee", D("70.00"), "C-"), ("al", None, None), ("cy", None, None)])
        self.assertEqual(list(rep["distribution"]), DEFAULT_SCALE.letters)
        self.assertEqual(rep["distribution"]["B"], 2)
        self.assertEqual(sum(rep["distribution"].values()), 3)
        self.assertEqual(rep["mean"], D("80.00"))
        self.assertEqual(rep["median"], D("85.00"))

    def test_report_empty(self):
        gb = exam_book(("ana", None))
        rep = class_report(gb)
        self.assertIsNone(rep["mean"])
        self.assertIsNone(rep["median"])
        self.assertEqual(sum(rep["distribution"].values()), 0)

    def test_csv_layout(self):
        gb = Gradebook()
        gb.add_category("Homework", 1)
        gb.add_assignment("HW1", "Homework", 10)
        gb.add_assignment("HW2", "Homework", 10)
        gb.add_student("zoe")
        gb.add_student("al")
        gb.record("zoe", "HW2", "7.5")
        gb.record("al", "HW1", None, excused=True)
        gb.record("al", "HW2", 6)
        gb.add_student("bo")
        text = export_csv(gb)
        self.assertEqual(text, "student,HW1,HW2,final,letter\nzoe,,7.50,75.00,C\nal,EX,6.00,60.00,D-\nbo,,,,\n")


if __name__ == "__main__":
    unittest.main()
