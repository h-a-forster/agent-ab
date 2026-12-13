import unittest
from datetime import date, datetime, time

from payroll import (Bracket, Deduction, Differentials, OvertimeRules, Shift, annual_tax,
                     classify_day, classify_weeks, compute_payslip, deduction_amounts,
                     differential_minutes, format_cents, marginal_rate, parse_money,
                     parse_timesheet, pay_lines, period_tax, round_cents, week_of)


class MoneyTests(unittest.TestCase):
    def test_round_half_up(self):
        self.assertEqual(round_cents("2.5"), 3)
        self.assertEqual(round_cents("2.49"), 2)

    def test_parse_and_format(self):
        self.assertEqual(parse_money("$1,234.5"), 123450)
        self.assertEqual(format_cents(-5), "-$0.05")


class TimesheetTests(unittest.TestCase):
    def test_overnight(self):
        (s,) = parse_timesheet("2026-11-17 22:00-06:00")
        self.assertEqual(s.end, datetime(2026, 11, 18, 6, 0))
        self.assertEqual(s.worked_minutes(), 480)
        self.assertEqual(s.workday, date(2026, 11, 17))

    def test_break(self):
        (s,) = parse_timesheet("2026-11-16 09:00-17:30 break 12:00-12:30  # lunch")
        self.assertEqual(s.worked_minutes(), 480)

    def test_bad_shift(self):
        with self.assertRaises(ValueError):
            Shift(datetime(2026, 1, 1, 9), datetime(2026, 1, 1, 9))

    def test_week_of_monday(self):
        self.assertEqual(week_of(date(2026, 11, 19)), date(2026, 11, 16))


class OvertimeTests(unittest.TestCase):
    def test_classify_day(self):
        self.assertEqual(classify_day(800), (480, 240, 80))
        self.assertEqual(classify_day(400), (400, 0, 0))

    def test_weekly_plain_days(self):
        text = "\n".join("2026-11-%d 09:00-17:00" % d for d in range(16, 22))
        (week,) = classify_weeks(parse_timesheet(text))
        self.assertEqual((week.regular, week.overtime), (2400, 480))
        self.assertEqual(week.days[-1].overtime, 480)


class DifferentialTests(unittest.TestCase):
    def test_weeknight(self):
        shifts = parse_timesheet("2026-11-17 20:00-02:00")
        d = Differentials(night_cents_per_hour=150)
        self.assertEqual(differential_minutes(shifts, d), {"night": 240, "weekend": 0})


class TaxTests(unittest.TestCase):
    BR = [Bracket(None, "0.20"), Bracket(1_000_000, "0.10")]

    def test_annual(self):
        self.assertEqual(annual_tax(1_500_000, self.BR), 200_000)
        self.assertEqual(marginal_rate(1_000_000, self.BR), self.BR[1].rate)

    def test_period(self):
        self.assertEqual(period_tax(50_000, self.BR, 52), 8077)


class PayslipTests(unittest.TestCase):
    def test_lines(self):
        shifts = parse_timesheet("2026-11-16 08:00-18:00")
        lines = pay_lines(shifts, 2000)
        self.assertEqual([(l.kind, l.minutes, l.amount) for l in lines],
                         [("regular", 480, 16000), ("overtime", 120, 6000)])

    def test_deductions_with_ytd(self):
        ded = [Deduction("retirement", True, percent="10", annual_cap=50_000)]
        amounts, new = deduction_amounts(300_000, ded, ytd={"retirement": 40_000, "union": 5})
        self.assertEqual(amounts, {"retirement": 10_000})
        self.assertEqual(new, {"retirement": 50_000, "union": 5})

    def test_payslip(self):
        shifts = parse_timesheet("2026-11-16 09:00-17:00")
        slip = compute_payslip(shifts, 2500, brackets=[Bracket(None, "0.10")],
                               deductions=[Deduction("union", False, fixed_cents=500)],
                               ytd={"union": 0})
        self.assertEqual((slip.gross, slip.taxable, slip.tax, slip.net), (20000, 20000, 2000, 17500))


if __name__ == "__main__":
    unittest.main()
