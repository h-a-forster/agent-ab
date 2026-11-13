import unittest
from datetime import date
from decimal import Decimal as D

from bankstmt import Transaction, parse_statement

HEADER = "Date    Description                        Debit      Credit      Balance"
ANCH = (HEADER.index("Debit") + 5, HEADER.index("Credit") + 6, HEADER.index("Balance") + 7)
PERIOD = "Period: 28 Dec 2023 to 27 Jan 2024"


def row(day, desc, debit=None, credit=None, balance=None, anchors=ANCH, shift=0):
    line = f"{day}  {desc}"
    for tok, anchor in zip((debit, credit, balance), anchors):
        if tok is not None:
            pad = anchor + shift - len(tok)
            assert len(line) < pad, (line, tok)
            line = line.ljust(pad) + tok
    return line


def opening(amount):
    return "Opening balance".ljust(ANCH[2] - len(amount)) + amount


def closing(amount):
    return "Closing balance".ljust(ANCH[2] - len(amount)) + amount


def parse(lines):
    return parse_statement("\n".join(lines) + "\n")


def T(line, d, desc, amount, balance=None):
    return Transaction(line, d, desc, D(amount), None if balance is None else D(balance))


class Basic(unittest.TestCase):
    def test_statement(self):
        lines = ["ACME BANK    Account 12-3456",            # 1
                 PERIOD,                                     # 2
                 HEADER,                                     # 3
                 opening("1,234.56"),                        # 4
                 row("29 Dec", "CARD 1234   COUNTDOWN", debit="45.60", balance="1,188.96"),  # 5
                 "        AUCKLAND   NZ  ",                  # 6
                 "",                                         # 7
                 "   Page 1 of 3   ",                        # 8
                 "\tREF 99",                                 # 9
                 row("02 Jan", "SALARY", credit="2,500.00"),  # 10
                 row("02 Jan", "RENT", debit="1000.00", balance="2,688.96"),  # 11
                 row("05 Jan", "", credit="0.04"),           # 12
                 closing("2,689.00")]                        # 13
        st = parse(lines)
        self.assertEqual(st.errors, [])
        self.assertEqual((st.opening, st.closing), (D("1234.56"), D("2689.00")))
        self.assertEqual(st.transactions, [
            T(5, date(2023, 12, 29), "CARD 1234 COUNTDOWN AUCKLAND NZ REF 99", "-45.60", "1188.96"),
            T(10, date(2024, 1, 2), "SALARY", "2500.00"),
            T(11, date(2024, 1, 2), "RENT", "-1000.00", "2688.96"),
            T(12, date(2024, 1, 5), "", "0.04"),
        ])

    def test_empty(self):
        st = parse_statement("")
        self.assertEqual((st.opening, st.closing, st.transactions, st.errors), (None, None, [], []))


class Balances(unittest.TestCase):
    def test_mismatch_resets_running_balance(self):
        lines = [PERIOD, HEADER, opening("100.00"),
                 row("29 Dec", "A", debit="10.00", balance="95.00"),      # 4 expected 90.00
                 row("30 Dec", "B", credit="5.00", balance="100.00"),     # 5 ok from 95
                 row("31 Dec", "C", debit="200.00", balance="100.00-"),   # 6 ok, negative
                 row("01 Jan", "D", credit="0.50"),                       # 7
                 closing("99.50-")]                                       # 8
        st = parse(lines)
        self.assertEqual(st.errors, [(4, "balance")])
        self.assertEqual([t.balance for t in st.transactions], [D("95.00"), D("100.00"), D("-100.00"), None])
        self.assertEqual(st.closing, D("-99.50"))

    def test_closing_mismatch_and_negative_opening(self):
        st = parse([PERIOD, HEADER, opening("25.00-"), row("29 Dec", "A", credit="25.00"), closing("1.00")])
        self.assertEqual(st.errors, [(5, "closing")])
        self.assertEqual((st.opening, st.closing), (D("-25.00"), D("1.00")))

    def test_second_opening_ignored(self):
        st = parse([PERIOD, HEADER, opening("10.00"), opening("50.00"), row("29 Dec", "A", credit="1.00", balance="11.00")])
        self.assertEqual(st.errors, [(4, "opening")])
        self.assertEqual(st.opening, D("10.00"))

    def test_missing_opening(self):
        st = parse([PERIOD, HEADER, row("29 Dec", "A", credit="1.00"), "   more", opening("5.00"),
                    row("30 Dec", "B", credit="1.00", balance="6.00")])
        self.assertEqual(st.errors, [(3, "opening")])
        self.assertEqual([t.description for t in st.transactions], ["B"])


class Dates(unittest.TestCase):
    def dates(self, period, days):
        lines = [period, HEADER, opening("0.00")] + [row(d, "X", credit="1.00") for d in days]
        st = parse(lines)
        return [t.date for t in st.transactions], st.errors

    def test_year_from_period(self):
        got, errors = self.dates(PERIOD, ["28 Dec", "31 Dec", "01 Jan", "27 Jan", "27 Dec", "28 Jan", "30 Feb",
                                          "15 Jun"])
        self.assertEqual(got, [date(2023, 12, 28), date(2023, 12, 31), date(2024, 1, 1), date(2024, 1, 27)])
        self.assertEqual(errors, [(8, "date"), (9, "date"), (10, "date"), (11, "date")])

    def test_leap_years(self):
        got, errors = self.dates("Period: 29 Feb 2024 to 28 Feb 2025", ["29 Feb", "28 Feb", "01 Mar"])
        self.assertEqual((got, errors), ([date(2024, 2, 29), date(2025, 2, 28), date(2024, 3, 1)], []))
        got, errors = self.dates("Period: 01 Mar 2023 to 29 Feb 2024", ["29 Feb", "28 Feb"])
        self.assertEqual((got, errors), ([date(2024, 2, 29), date(2024, 2, 28)], []))

    def test_invalid_periods_are_other_lines(self):
        for period in ["Period: 28 Dec 2023 to 28 Dec 2024", "Period: 29 Feb 2024 to 01 Mar 2025",
                       "Period: 28 Dec 2023 to 27 Dec 2023", "Period: 30 Feb 2024 to 01 Mar 2024",
                       "Period: 28 Dec 2023  to 27 Jan 2024", "Period: 8 Dec 2023 to 27 Jan 2024",
                       "Period: 28 DEC 2023 to 27 Jan 2024"]:
            got, errors = self.dates(period, ["29 Dec"])
            self.assertEqual(errors, [(4, "date")], period)

    def test_period_line_with_indent_and_replacement(self):
        lines = ["   Period: 01 Jan 2024 to 31 Jan 2024  ", HEADER, opening("0.00"), row("05 Jan", "A", credit="1.00"),
                 "Period: 01 Feb 2024 to 29 Feb 2024", row("05 Jan", "B", credit="1.00"),
                 row("05 Feb", "C", credit="1.00")]
        st = parse(lines)
        self.assertEqual(st.errors, [(6, "date")])
        self.assertEqual([t.date for t in st.transactions], [date(2024, 1, 5), date(2024, 2, 5)])


class Columns(unittest.TestCase):
    def test_nearest_anchor(self):
        lines = [PERIOD, HEADER, opening("0.00"),
                 row("29 Dec", "A", credit="5.00", shift=-5),    # 4: ends 5 left of Credit anchor (Debit is 12 away)
                 row("29 Dec", "B", debit="5.00", shift=4),      # 5: still nearer Debit than Credit
                 row("29 Dec", "C", credit="5.00", shift=6)]     # 6: equidistant Credit/Balance? no: 6 vs 7
        st = parse(lines)
        self.assertEqual(st.errors, [])
        self.assertEqual([t.amount for t in st.transactions], [D("5.00"), D("-5.00"), D("5.00")])

    def test_layout_errors(self):
        mid = (ANCH[0] + ANCH[1]) // 2
        assert ANCH[0] + ANCH[1] == 2 * mid
        tie = "29 Dec  TIE".ljust(mid - 4) + "1.00"
        lines = [PERIOD, HEADER, opening("0.00"),
                 tie,                                                     # 4 equally near
                 "29 Dec  TWO".ljust(ANCH[0] - 10) + "1.00  1.00",        # 5 both nearest Debit
                 row("29 Dec", "MINUS", credit="1.00-"),                  # 6 minus outside Balance
                 "29 Dec  NOTHING",                                       # 7
                 row("29 Dec", "BAD", credit="12,34.56"),                 # 8 not an amount
                 row("29 Dec", "XFER 100.00", debit="100.00"),            # 9 description token is an amount
                 row("29 Dec", "OK 100.00 REF", debit="100.00"),          # 10
                 row("29 Dec", "BOTH", debit="1.00", credit="1.00"),      # 11
                 row("29 Dec", "BAL", balance="1.00"),                    # 12
                 row("29 Dec", "BIG", credit="1234,567.00")]              # 13
        st = parse(lines)
        self.assertEqual(st.errors, [(4, "layout"), (5, "layout"), (6, "layout"), (7, "layout"), (8, "layout"),
                                     (9, "layout"), (11, "amount"), (12, "amount"), (13, "layout")])
        self.assertEqual([(t.line, t.description, t.amount) for t in st.transactions],
                         [(10, "OK 100.00 REF", D("-100.00"))])

    def test_no_header(self):
        st = parse([opening("0.00"), row("29 Dec", "A", credit="1.00")])
        self.assertEqual(st.errors, [(2, "layout")])

    def test_error_order(self):
        st = parse([HEADER, row("29 Dec", "A", debit="1.00", credit="1.00")])
        self.assertEqual(st.errors, [(2, "amount")])
        st = parse([HEADER, row("29 Dec", "A", credit="1.00")])
        self.assertEqual(st.errors, [(2, "date")])
        st = parse([PERIOD, HEADER, row("29 Dec", "A", credit="1.00")])
        self.assertEqual(st.errors, [(3, "opening")])

    def test_header_replaced_after_page_break(self):
        new_header = "Date  Description   Debit   Credit   Balance"
        anchors = (new_header.index("Debit") + 5, new_header.index("Credit") + 6, new_header.index("Balance") + 7)
        lines = [PERIOD, HEADER, opening("10.00"), row("29 Dec", "A", credit="1.00"),
                 "Page 1 of 2", new_header,
                 row("30 Dec", "B", debit="2.00", anchors=anchors),
                 row("30 Dec", "C", credit="3.00", balance="12.00", anchors=anchors),
                 row("31 Dec", "D", credit="3.00")]  # old layout: now nearest Balance
        st = parse(lines)
        self.assertEqual(st.errors, [(9, "amount")])
        self.assertEqual([t.amount for t in st.transactions], [D("1.00"), D("-2.00"), D("3.00")])

    def test_amount_forms(self):
        lines = [PERIOD, HEADER, opening("0.00"), row("29 Dec", "A", credit="1234.56"),
                 row("29 Dec", "B", credit="1,234,567.89"), row("29 Dec", "C", credit="0.05")]
        st = parse(lines)
        self.assertEqual([t.amount for t in st.transactions], [D("1234.56"), D("1234567.89"), D("0.05")])

    def test_tabs_expanded(self):
        line = "02 Jan\tTAB DESC\t\t\t" + " " * (ANCH[1] - 40 - 5) + "10.00"
        st = parse([PERIOD, HEADER, opening("0.00"), line])
        self.assertEqual(st.errors, [])
        self.assertEqual([(t.description, t.amount) for t in st.transactions], [("TAB DESC", D("10.00"))])


class Continuations(unittest.TestCase):
    def test_chain_rules(self):
        lines = [PERIOD, HEADER, opening("0.00"),
                 row("29 Dec", "A", credit="1.00"),     # 4
                 "  a1",                                # 5
                 "Some other line",                     # 6 breaks the chain
                 "  lost",                              # 7
                 row("30 Dec", "B", credit="1.00", balance="3.00"),  # 8 balance error, still kept
                 "     b1   b2 ",                       # 9
                 row("31 Dec", "C", credit="1.00-"),    # 10 dropped
                 "  c1",                                # 11 dropped with it
                 opening("9.00"),                       # 12 error, breaks chain
                 "  x",                                 # 13
                 row("01 Jan", "", credit="1.00"),      # 14
                 "   d1"]                               # 15
        st = parse(lines)
        self.assertEqual(st.errors, [(8, "balance"), (10, "layout"), (12, "opening")])
        self.assertEqual([t.description for t in st.transactions], ["A a1", "B b1 b2", "d1"])


if __name__ == "__main__":
    unittest.main()
