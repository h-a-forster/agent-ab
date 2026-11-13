import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from payroll import (Bracket, Deduction, Differentials, OvertimeRules, Shift, annual_tax,
                     classify_day, classify_weeks, compute_payslip, deduction_amounts,
                     differential_minutes, differential_pay, format_cents, marginal_rate,
                     parse_money, parse_timesheet, pay_lines, period_tax, period_totals,
                     pro_rata, round_cents, week_of)


def days(spec):
    """'16 07:00-17:00, 17 ...' in November 2026 -> shifts."""
    lines = []
    for part in spec.split(","):
        d, rng = part.split()
        lines.append("2026-11-%02d %s" % (int(d), rng))
    return parse_timesheet("\n".join(lines))


def lines_of(shifts, rate, **kw):
    return [(l.kind, l.minutes, l.amount) for l in pay_lines(shifts, rate, **kw)]


# 2026-11-16 is a Monday; 2026-11-15 a Sunday; 2026-11-21 a Saturday.


class WeeklyOvertimeSymptoms(unittest.TestCase):
    def test_five_ten_hour_days(self):
        shifts = days("16 07:00-17:00, 17 07:00-17:00, 18 07:00-17:00, 19 07:00-17:00, 20 07:00-17:00")
        (week,) = classify_weeks(shifts)
        self.assertEqual((week.worked, week.regular, week.overtime, week.double), (3000, 2400, 600, 0))
        self.assertEqual([(d.regular, d.overtime, d.double) for d in week.days], [(480, 120, 0)] * 5)

    def test_pay_lines_and_payslip(self):
        shifts = days("16 07:00-17:00, 17 07:00-17:00, 18 07:00-17:00, 19 07:00-17:00, 20 07:00-17:00")
        self.assertEqual(lines_of(shifts, 2000), [("regular", 2400, 80000), ("overtime", 600, 30000)])
        self.assertEqual(compute_payslip(shifts, 2000).gross, 110000)
        self.assertEqual(period_totals(shifts),
                         {"worked": 3000, "regular": 2400, "overtime": 600, "double": 0})

    def test_double_time_day_then_weekly(self):
        shifts = days("16 06:00-19:00, 17 09:00-17:00, 18 09:00-17:00, 19 09:00-17:00, "
                      "20 09:00-17:00, 21 09:00-17:00")
        (week,) = classify_weeks(shifts)
        self.assertEqual([(d.regular, d.overtime, d.double) for d in week.days],
                         [(480, 240, 60), (480, 0, 0), (480, 0, 0), (480, 0, 0), (480, 0, 0), (0, 480, 0)])

    def test_threshold_crossed_mid_day(self):
        shifts = days("16 08:00-17:00, 17 08:00-17:00, 18 08:00-17:00, 19 08:00-17:00, "
                      "20 08:00-17:00, 21 08:00-12:00")
        (week,) = classify_weeks(shifts)
        self.assertEqual([(d.regular, d.overtime) for d in week.days],
                         [(480, 60)] * 5 + [(0, 240)])
        shifts = days("16 07:00-17:00, 17 09:00-17:00, 18 09:00-17:00, 19 09:00-17:00, "
                      "20 09:00-15:00, 21 09:00-13:00")
        (week,) = classify_weeks(shifts)
        self.assertEqual([(d.regular, d.overtime) for d in week.days],
                         [(480, 120), (480, 0), (480, 0), (480, 0), (360, 0), (120, 120)])

    def test_weekly_only_rules(self):
        rules = OvertimeRules(daily_regular=None, daily_double=None)
        shifts = days("16 07:00-17:00, 17 07:00-17:00, 18 07:00-17:00, 19 07:00-17:00, 20 07:00-17:00")
        (week,) = classify_weeks(shifts, rules)
        self.assertEqual([(d.regular, d.overtime) for d in week.days],
                         [(600, 0), (600, 0), (600, 0), (600, 0), (0, 600)])

    def test_weekly_rule_off(self):
        rules = OvertimeRules(weekly_regular=None)
        shifts = days(", ".join("%d 09:00-17:00" % d for d in range(16, 23)))
        self.assertEqual(period_totals(shifts, rules)["overtime"], 0)


class WeekendDifferentialSymptoms(unittest.TestCase):
    D = Differentials(night_cents_per_hour=150, weekend_cents_per_hour=200)

    def test_friday_night_into_saturday(self):
        shifts = parse_timesheet("2026-11-20 22:00-06:00")
        self.assertEqual(differential_minutes(shifts, self.D), {"night": 120, "weekend": 360})
        self.assertEqual(differential_pay(shifts, self.D), {"night": 300, "weekend": 1200})

    def test_sunday_night_into_monday(self):
        shifts = parse_timesheet("2026-11-22 20:00-04:00")
        self.assertEqual(differential_minutes(shifts, self.D), {"night": 240, "weekend": 240})
        self.assertEqual(differential_pay(shifts, self.D), {"night": 600, "weekend": 800})

    def test_pay_lines(self):
        shifts = parse_timesheet("2026-11-20 22:00-06:00")
        self.assertEqual(lines_of(shifts, 2000, diffs=self.D),
                         [("regular", 480, 16000), ("night", 120, 300), ("weekend", 360, 1200)])

    def test_break_after_midnight(self):
        shifts = parse_timesheet("2026-11-20 21:00-07:00 break 01:00-01:30")
        # Fri 21-22 nothing, Fri 22-24 night, Sat 00-07 weekend minus the break.
        self.assertEqual(differential_minutes(shifts, self.D), {"night": 120, "weekend": 390})

    def test_night_rate_higher_wins_on_weekend(self):
        d = Differentials(night_cents_per_hour=300, weekend_cents_per_hour=100)
        shifts = parse_timesheet("2026-11-20 20:00-08:00")
        self.assertEqual(differential_minutes(shifts, d), {"night": 480, "weekend": 120})
        self.assertEqual(differential_pay(shifts, d), {"night": 2400, "weekend": 200})

    def test_equal_rates_count_as_weekend(self):
        d = Differentials(night_cents_per_hour=200, weekend_cents_per_hour=200)
        shifts = parse_timesheet("2026-11-21 20:00-02:00")
        self.assertEqual(differential_minutes(shifts, d), {"night": 0, "weekend": 360})
        shifts = parse_timesheet("2026-11-22 23:00-01:00")
        self.assertEqual(differential_minutes(shifts, d), {"night": 60, "weekend": 60})

    def test_weekday_day_shift_has_none(self):
        shifts = parse_timesheet("2026-11-18 09:00-17:00")
        self.assertEqual(differential_minutes(shifts, self.D), {"night": 0, "weekend": 0})
        self.assertEqual(lines_of(shifts, 1000, diffs=self.D), [("regular", 480, 8000)])

    def test_zero_rate_category_does_not_qualify(self):
        shifts = parse_timesheet("2026-11-20 20:00-02:00")
        d = Differentials(night_cents_per_hour=150)
        self.assertEqual(differential_minutes(shifts, d), {"night": 240, "weekend": 0})
        d = Differentials(weekend_cents_per_hour=90)
        self.assertEqual(differential_minutes(shifts, d), {"night": 0, "weekend": 120})
        self.assertEqual(lines_of(shifts, 1000, diffs=d), [("regular", 360, 6000), ("weekend", 120, 180)])

    def test_custom_window(self):
        d = Differentials(night_cents_per_hour=100, night_start=time(1, 0), night_end=time(5, 0))
        shifts = parse_timesheet("2026-11-17 00:00-06:00")
        self.assertEqual(differential_minutes(shifts, d), {"night": 240, "weekend": 0})


class WorkweekSymptoms(unittest.TestCase):
    def test_week_of_every_start(self):
        for week_start in range(7):
            for offset in range(21):
                day = date(2026, 11, 1) + timedelta(days=offset)
                got = week_of(day, week_start)
                self.assertEqual(got.weekday(), week_start, (day, week_start))
                self.assertTrue(day - timedelta(days=6) <= got <= day, (day, week_start, got))

    def test_week_of_examples(self):
        self.assertEqual(week_of(date(2026, 11, 16), 6), date(2026, 11, 15))
        self.assertEqual(week_of(date(2026, 11, 21), 6), date(2026, 11, 15))
        self.assertEqual(week_of(date(2026, 11, 15), 6), date(2026, 11, 15))
        self.assertEqual(week_of(date(2026, 11, 16), 2), date(2026, 11, 11))

    def test_sunday_week_grouping(self):
        shifts = days(", ".join("%d 09:00-17:00" % d for d in range(15, 22)))
        weeks = classify_weeks(shifts, OvertimeRules(week_start=6))
        self.assertEqual([w.week_start for w in weeks], [date(2026, 11, 15)])
        self.assertEqual((weeks[0].regular, weeks[0].overtime), (2400, 960))
        self.assertEqual([d.day for d in weeks[0].days], [date(2026, 11, d) for d in range(15, 22)])

    def test_sunday_week_pay(self):
        shifts = days(", ".join("%d 09:00-17:00" % d for d in range(15, 22)))
        rules = OvertimeRules(week_start=6)
        self.assertEqual(period_totals(shifts, rules)["overtime"], 960)
        self.assertEqual(lines_of(shifts, 1000, rules=rules),
                         [("regular", 2400, 40000), ("overtime", 960, 24000)])

    def test_two_wednesday_weeks(self):
        shifts = days(", ".join("%d 09:00-17:00" % d for d in range(16, 26)))
        weeks = classify_weeks(shifts, OvertimeRules(week_start=2))
        self.assertEqual([w.week_start for w in weeks],
                         [date(2026, 11, 11), date(2026, 11, 18), date(2026, 11, 25)])
        self.assertEqual([len(w.days) for w in weeks], [2, 7, 1])
        self.assertEqual([w.overtime for w in weeks], [0, 960, 0])

    def test_overnight_shift_belongs_to_start_week(self):
        shifts = parse_timesheet("2026-11-14 22:00-06:00")
        (week,) = classify_weeks(shifts, OvertimeRules(week_start=6))
        self.assertEqual(week.week_start, date(2026, 11, 8))
        self.assertEqual(week.days[0].day, date(2026, 11, 14))
        self.assertEqual(week.days[0].worked, 480)

    def test_monday_default_unchanged(self):
        shifts = days("15 09:00-17:00, 16 09:00-17:00")
        weeks = classify_weeks(shifts)
        self.assertEqual([w.week_start for w in weeks], [date(2026, 11, 9), date(2026, 11, 16)])


BR = [Bracket(1_000_000, "0.10"), Bracket(4_000_000, "0.22"), Bracket(None, "0.35")]


class TaxSymptoms(unittest.TestCase):
    def test_period_tax_rounds_once(self):
        self.assertEqual(period_tax(38_504, BR, 26), 3855)
        self.assertEqual(period_tax(83_334, BR, 12), 8333)
        self.assertEqual(period_tax(1_003, BR, 2), 100)

    def test_period_tax_unchanged_cases(self):
        self.assertEqual(period_tax(0, BR, 26), 0)
        self.assertEqual(period_tax(50_000, BR, 52), 8692)
        self.assertEqual(period_tax(500_000, BR, 12), 121_667)

    def test_payslip_tax(self):
        shifts = parse_timesheet("2026-11-16 09:00-17:00")
        slip = compute_payslip(shifts, 4813, brackets=BR, periods_per_year=26)
        self.assertEqual((slip.gross, slip.taxable, slip.tax, slip.net), (38_504, 38_504, 3855, 34_649))

    def test_annual_tax_still_rounded_int(self):
        value = annual_tax(1_000_001, BR)
        self.assertIsInstance(value, int)
        self.assertEqual(value, 100_000)
        self.assertEqual(annual_tax(1_001_104, BR), 100_243)
        self.assertEqual(annual_tax(5_000_000, BR), 100_000 + 660_000 + 350_000)
        self.assertEqual(annual_tax(0, BR), 0)

    def test_bracket_order_and_validation(self):
        shuffled = [BR[2], BR[0], BR[1]]
        self.assertEqual(annual_tax(4_500_000, shuffled), 100_000 + 660_000 + 175_000)
        with self.assertRaises(ValueError):
            annual_tax(10, [Bracket(100, "0.1"), Bracket(100, "0.2"), Bracket(None, "0.3")])
        with self.assertRaises(ValueError):
            annual_tax(10, [Bracket(100, "0.1")])

    def test_marginal_rate_bounds(self):
        self.assertEqual(marginal_rate(1_000_000, BR), Decimal("0.10"))
        self.assertEqual(marginal_rate(1_000_001, BR), Decimal("0.22"))
        self.assertEqual(marginal_rate(4_000_000, BR), Decimal("0.22"))
        self.assertEqual(marginal_rate(9_000_000, BR), Decimal("0.35"))


class YtdSymptoms(unittest.TestCase):
    DED = [Deduction("retirement", True, percent="10", annual_cap=50_000)]

    def test_repeated_payslips(self):
        shifts = parse_timesheet("2026-11-16 08:00-16:00")
        slips = [compute_payslip(shifts, 37_500, deductions=self.DED) for _ in range(3)]
        for slip in slips:
            self.assertEqual(slip.pre_tax, {"retirement": 30_000})
            self.assertEqual(slip.ytd, {"retirement": 30_000})
            self.assertEqual(slip.net, 270_000)

    def test_caller_ytd_not_modified(self):
        shifts = parse_timesheet("2026-11-16 08:00-16:00")
        ytd = {"retirement": 40_000, "other": 7}
        slip = compute_payslip(shifts, 37_500, deductions=self.DED, ytd=ytd)
        self.assertEqual(ytd, {"retirement": 40_000, "other": 7})
        self.assertEqual(slip.pre_tax, {"retirement": 10_000})
        self.assertEqual(slip.ytd, {"retirement": 50_000, "other": 7})
        again = compute_payslip(shifts, 37_500, deductions=self.DED, ytd=ytd)
        self.assertEqual(again.pre_tax, {"retirement": 10_000})

    def test_deduction_amounts_default(self):
        first = deduction_amounts(300_000, self.DED)
        second = deduction_amounts(300_000, self.DED)
        self.assertEqual(first, ({"retirement": 30_000}, {"retirement": 30_000}))
        self.assertEqual(second, first)

    def test_deduction_amounts_does_not_modify_ytd(self):
        ytd = {"retirement": 45_000}
        amounts, new = deduction_amounts(300_000, self.DED, ytd=ytd)
        self.assertEqual(amounts, {"retirement": 5_000})
        self.assertEqual(new, {"retirement": 50_000})
        self.assertEqual(ytd, {"retirement": 45_000})
        self.assertIsNot(new, ytd)

    def test_cap_exhausted_never_negative(self):
        amounts, new = deduction_amounts(300_000, self.DED, ytd={"retirement": 60_000})
        self.assertEqual(amounts, {"retirement": 0})
        self.assertEqual(new, {"retirement": 60_000})


class DeductionRegression(unittest.TestCase):
    def test_order_caps_and_available(self):
        ded = [
            Deduction("a", True, percent="12.5", per_period_cap=10_000),
            Deduction("b", True, fixed_cents=7_000),
            Deduction("c", True, fixed_cents=9_000),
        ]
        amounts, new = deduction_amounts(80_000, ded, available_cents=20_000)
        self.assertEqual(list(amounts.items()), [("a", 10_000), ("b", 7_000), ("c", 3_000)])
        self.assertEqual(new, {"a": 10_000, "b": 7_000, "c": 3_000})

    def test_percent_rounds_half_up(self):
        amounts, _ = deduction_amounts(1_001, [Deduction("x", False, percent="5")])
        self.assertEqual(amounts, {"x": 50})
        amounts, _ = deduction_amounts(1_010, [Deduction("x", False, percent="5")])
        self.assertEqual(amounts, {"x": 51})

    def test_duplicate_names(self):
        with self.assertRaises(ValueError):
            deduction_amounts(100, [Deduction("x", True, fixed_cents=1), Deduction("x", False, fixed_cents=1)])
        with self.assertRaises(ValueError):
            compute_payslip([], 1000, deductions=[Deduction("x", True, fixed_cents=1),
                                                   Deduction("x", False, fixed_cents=1)])

    def test_payslip_pipeline(self):
        shifts = parse_timesheet("2026-11-16 09:00-17:00")
        ded = [
            Deduction("union", False, fixed_cents=1_500),
            Deduction("retirement", True, percent="5"),
            Deduction("garnish", False, fixed_cents=50_000),
        ]
        slip = compute_payslip(shifts, 2500, brackets=[Bracket(None, "0.10")], periods_per_year=52,
                               deductions=ded)
        self.assertEqual(slip.gross, 20_000)
        self.assertEqual(slip.pre_tax, {"retirement": 1_000})
        self.assertEqual(slip.taxable, 19_000)
        self.assertEqual(slip.tax, 1_900)
        self.assertEqual(list(slip.post_tax.items()), [("union", 1_500), ("garnish", 15_600)])
        self.assertEqual(slip.net, 0)
        self.assertEqual(slip.ytd, {"retirement": 1_000, "union": 1_500, "garnish": 15_600})


class GeneralRegression(unittest.TestCase):
    def test_money(self):
        self.assertEqual(round_cents("0.5"), 1)
        self.assertEqual(round_cents("-0.5"), -1)
        self.assertEqual(round_cents("1.4999"), 1)
        self.assertEqual(pro_rata(1234, 61, "1.5"), round_cents(Decimal(1234) * 61 * Decimal("1.5") / 60))
        self.assertEqual(parse_money("-$0.05"), -5)
        with self.assertRaises(ValueError):
            parse_money("1.234")
        with self.assertRaises(TypeError):
            round_cents(1.5)
        self.assertEqual(format_cents(123456789), "$1,234,567.89")

    def test_timesheet(self):
        a, b, c = parse_timesheet("# header\n\n2026-11-16 09:00-09:00\n"
                                  "2026-11-17 20:00-04:00 break 02:00-02:15 break 23:00-23:30\n"
                                  "2026-11-19 10:00-12:00\n")
        self.assertEqual(a.worked_minutes(), 1440)
        self.assertEqual(b.breaks[0][0], datetime(2026, 11, 17, 23, 0))
        self.assertEqual(b.breaks[1], (datetime(2026, 11, 18, 2, 0), datetime(2026, 11, 18, 2, 15)))
        self.assertEqual(b.worked_minutes(), 435)
        self.assertEqual(c.workday, date(2026, 11, 19))
        with self.assertRaises(ValueError):
            parse_timesheet("2026-11-16 09:00-17:00 break 18:00-18:30")
        with self.assertRaises(ValueError):
            Shift(datetime(2026, 1, 1, 9), datetime(2026, 1, 1, 17),
                  ((datetime(2026, 1, 1, 10), datetime(2026, 1, 1, 11)),
                   (datetime(2026, 1, 1, 10, 30), datetime(2026, 1, 1, 12))))

    def test_classify_day_rules(self):
        self.assertEqual(classify_day(480), (480, 0, 0))
        self.assertEqual(classify_day(720), (480, 240, 0))
        self.assertEqual(classify_day(721), (480, 240, 1))
        self.assertEqual(classify_day(800, OvertimeRules(daily_regular=None)), (720, 0, 80))
        self.assertEqual(classify_day(800, OvertimeRules(daily_double=None)), (480, 320, 0))

    def test_same_day_shifts_add_up(self):
        shifts = parse_timesheet("2026-11-16 06:00-11:00\n2026-11-16 15:00-20:00")
        (week,) = classify_weeks(shifts)
        self.assertEqual([(d.worked, d.regular, d.overtime) for d in week.days], [(600, 480, 120)])

    def test_overnight_counts_on_start_day(self):
        shifts = parse_timesheet("2026-11-16 18:00-06:00\n2026-11-17 18:00-22:00")
        (week,) = classify_weeks(shifts)
        self.assertEqual([(d.day, d.worked, d.overtime) for d in week.days],
                         [(date(2026, 11, 16), 720, 240), (date(2026, 11, 17), 240, 0)])

    def test_pay_lines_order_and_multipliers(self):
        shifts = parse_timesheet("2026-11-21 06:00-20:00")
        d = Differentials(weekend_cents_per_hour=100)
        lines = pay_lines(shifts, 1999, diffs=d, overtime_multiplier="1.5", double_multiplier="2")
        self.assertEqual([(l.kind, l.minutes, l.cents_per_hour, l.amount) for l in lines], [
            ("regular", 480, Decimal(1999), 15992),
            ("overtime", 240, Decimal("2998.5"), 11994),
            ("double", 120, Decimal(3998), 7996),
            ("weekend", 840, Decimal(100), 1400),
        ])
        self.assertEqual(lines_of([], 1000), [])


if __name__ == "__main__":
    unittest.main()
