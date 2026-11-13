import unittest
from datetime import date
from decimal import Decimal

from batchfile import Entry, read_file

A1, A2, A3, A4, A5 = "1234567897", "9876543217", "5550001118", "0000000018", "4000000002"
BLANK = " " * 8


def H(d="20240301", bid="BATCH1", cur="EUR"):
    return "H" + d + bid + cur


def D(acct, name, amt, vdate=BLANK, code="CR", ref=""):
    return "D" + acct + name.ljust(30) + amt + vdate + code + ref


def T(count, accounts=(), net="000000000000000"):
    return "T" + f"{count:06d}" + f"{sum(int(a) for a in accounts) % 10 ** 13:013d}" + net


def T_raw(count, hash13, net):
    return "T" + count + hash13 + net


def read(lines):
    return read_file("\n".join(lines) + "\n")


class Accepted(unittest.TestCase):
    def test_batch_with_reversal(self):
        lines = [H(),
                 D(A1, "Alice Smith", "0000001234D", code="CR", ref="INV-1"),
                 D(A2, "Bob", "0000000500}", "20240305", "DR", "INV-2"),
                 D(A1, "Alice Smith", "0000001234M", code="RV", ref="INV-1"),
                 D(A3, "Carol", "0000000010{", code="CR"),
                 T(4, [A1, A2, A1, A3], "00000000000490}")]
        res = read(lines)
        self.assertEqual(res.errors, [])
        (b,) = res.batches
        self.assertEqual((b.batch_id, b.date, b.currency, b.status, b.errors),
                         ("BATCH1", date(2024, 3, 1), "EUR", "accepted", []))
        self.assertEqual(b.entries, [
            Entry(3, A2, "Bob", Decimal("-50.00"), date(2024, 3, 5), "DR", "INV-2"),
            Entry(5, A3, "Carol", Decimal("1.00"), date(2024, 3, 1), "CR", ""),
        ])

    def test_zoned_values(self):
        cases = {"0000012345{": "1234.50", "0000000001J": "-0.11", "0000000000A": "0.01",
                 "00000000099": "0.99", "9999999999I": "999999999.99", "0000000010R": "-1.09"}
        for amt, value in cases.items():
            sign_ok = "DR" if value.startswith("-") else "CR"
            net = amt.rjust(15, "0")
            res = read([H(), D(A4, "Z", amt, code=sign_ok), T(1, [A4], net)])
            b = res.batches[0]
            self.assertEqual(b.errors, [], amt)
            self.assertEqual(b.entries[0].amount, Decimal(value), amt)

    def test_line_handling(self):
        rec = D(A5, "Dee   Dee", "0000000100{", "20240302", "CR", "REF 12")
        text = ("\r\n".join([H().ljust(80), "", "   \t", rec + "   ", T(1, [A5], "00000000000100{")])
                + "\r\n")
        b = read_file(text).batches[0]
        self.assertEqual(b.errors, [])
        self.assertEqual(b.entries, [Entry(4, A5, "Dee   Dee", Decimal("10.00"), date(2024, 3, 2), "CR", "REF 12")])


class DetailErrors(unittest.TestCase):
    def test_each_check(self):
        lines = [H("20240301", "BATCH2", "USD"),
                 D("1234567890", "X", "0000000010{"),
                 D("12345678 7", "X", "0000000010{"),
                 D(A1, "", "0000000010{"),
                 D(A1, "X", "0000000000{"),
                 D(A1, "X", "0000000000}"),
                 D(A1, "X", "0000000012Z"),
                 D(A1, "X", " 000000012A"),
                 D(A1, "X", "0000000010{", "20240229"),
                 D(A1, "X", "0000000010{", "20240230"),
                 D(A1, "X", "0000000010{", "2024031 "),
                 D(A1, "X", "0000000010{", code="XX"),
                 D(A1, "X", "0000000010}", code="CR"),
                 D(A2, "X", "0000000010{", code="DR"),
                 D(A1, "X", "0000000010}", code="RV", ref="NOPE"),
                 D(A1, "X", "0000000010{", "20240301", "CR", "OK"),
                 T_raw("000099", "0" * 13, "0" * 15)]
        b = read(lines).batches[0]
        self.assertEqual(b.status, "rejected")
        self.assertEqual(b.errors, [(2, "account"), (3, "account"), (4, "name"), (5, "amount"), (6, "amount"),
                                    (7, "amount"), (8, "amount"), (9, "date"), (10, "date"), (11, "date"),
                                    (12, "code"), (13, "sign"), (14, "sign"), (15, "reversal"), (17, "count")])
        self.assertEqual([e.line for e in b.entries], [16])

    def test_first_error_only(self):
        b = read([H(), D("1234567890", "", "garbage!!!!", "99999999", "ZZ"), T(1)]).batches[0]
        self.assertEqual(b.errors, [(2, "account")])
        b = read([H(), D(A1, "X", "0000000010}", "20230101", "QQ"), T(1)]).batches[0]
        self.assertEqual(b.errors, [(2, "date")])

    def test_detail_errors_skip_hash_and_total(self):
        b = read([H(), D(A1, "X", "0000000010{"), D(A1, "", "0000000010{"), T_raw("000002", "1" * 13, "0" * 15)]).batches[0]
        self.assertEqual(b.errors, [(3, "name")])


class Reversals(unittest.TestCase):
    def test_matching_rules(self):
        lines = [H(),
                 D(A1, "X", "0000000010{", code="RV", ref="R1"),       # 2 before original
                 D(A1, "X", "0000000010{", code="CR", ref="R1"),       # 3
                 D(A1, "X", "0000000010{", code="CR", ref="R1"),       # 4
                 D(A2, "Y", "0000000010}", code="RV", ref="R1"),       # 5 other account
                 D(A1, "X", "0000000011}", code="RV", ref="R1"),       # 6 other amount
                 D(A1, "X", "0000000010}", code="RV", ref="R1"),       # 7 reverses 3
                 D(A1, "X", "0000000010}", code="RV", ref="R1"),       # 8 reverses 4
                 D(A1, "X", "0000000010}", code="RV", ref="R1"),       # 9 nothing left
                 D(A2, "Y", "0000000020}", code="DR"),                 # 10 empty reference
                 D(A2, "Y", "0000000020{", code="RV"),                 # 11 cannot match empty ref
                 D(A2, "Y", "0000000030}", "20240201", "DR", "R2"),    # 12 has an error
                 D(A2, "Y", "0000000030{", code="RV", ref="R2"),       # 13 cannot reverse it
                 D(A3, "Z", "0000000040}", code="DR", ref="R3"),       # 14
                 D(A3, "Z", "0000000040{", code="RV", ref="R3"),       # 15 reverses a DR
                 T(14)]
        b = read(lines).batches[0]
        self.assertEqual(b.errors, [(2, "reversal"), (5, "reversal"), (6, "reversal"), (9, "reversal"),
                                    (11, "reversal"), (12, "date"), (13, "reversal")])
        self.assertEqual([e.line for e in b.entries], [10])

    def test_earliest_match_reversed(self):
        lines = [H(), D(A1, "X", "0000000010{", code="CR", ref="R"), D(A1, "X", "0000000010{", "20240302", "CR", "R"),
                 D(A1, "X", "0000000010}", code="RV", ref="R"), T(3, [A1, A1, A1], "00000000000010{")]
        b = read(lines).batches[0]
        self.assertEqual(b.errors, [])
        self.assertEqual([(e.line, e.value_date) for e in b.entries], [(3, date(2024, 3, 2))])

    def test_reversals_counted_in_totals(self):
        lines = [H(), D(A1, "X", "0000000010{", code="CR", ref="R"), D(A1, "X", "0000000010}", code="RV", ref="R"),
                 T(2, [A1, A1], "000000000000000")]
        b = read(lines).batches[0]
        self.assertEqual((b.status, b.entries, b.errors), ("accepted", [], []))
        lines[-1] = T(1, [A1], "00000000000010{")
        self.assertEqual(read(lines).batches[0].errors, [(4, "count"), (4, "hash"), (4, "total")])


class Trailer(unittest.TestCase):
    BODY = [H(), D(A1, "X", "0000000010{"), D(A2, "Y", "0000000025}", code="DR")]

    def test_ok_and_each_mismatch(self):
        good = T(2, [A1, A2], "00000000000015}")
        self.assertEqual(read(self.BODY + [good]).batches[0].status, "accepted")
        self.assertEqual(read(self.BODY + [T(3, [A1, A2], "00000000000015}")]).batches[0].errors, [(4, "count")])
        self.assertEqual(read(self.BODY + [T(2, [A1], "00000000000015}")]).batches[0].errors, [(4, "hash")])
        self.assertEqual(read(self.BODY + [T(2, [A1, A2], "00000000000015E")]).batches[0].errors, [(4, "total")])
        self.assertEqual(read(self.BODY + [T(2, [A1, A2], "000000000000150")]).batches[0].errors, [(4, "total")])

    def test_hash_modulo(self):
        accounts = ["9999999999"] * 1001
        lines = [H()] + [D("9999999999", "N", "0000000001{")] * 1001
        lines.append(T(1001, accounts, "00000000001001{"))
        b = read(lines).batches[0]
        self.assertEqual(b.errors, [])
        self.assertEqual(T(1001, accounts)[7:20], f"{9999999999 * 1001 - 10 ** 13:013d}")

    def test_malformed(self):
        for t in [T_raw("00000A", "0" * 13, "0" * 15), T_raw("000002", "0" * 12 + "x", "0" * 15),
                  T_raw("000002", "0" * 13, "0" * 14 + "S"), T_raw("000002", "0" * 13, " " * 15), "T"]:
            self.assertEqual(read(self.BODY + [t]).batches[0].errors, [(4, "trailer")], t)


class Structure(unittest.TestCase):
    def test_sequence_and_missing_trailers(self):
        lines = [D(A1, "X", "0000000010{"),                  # 1
                 T(0),                                        # 2
                 H(bid="BATCHA"),                             # 3
                 D(A1, "X", "0000000010{"),                  # 4
                 H(bid="BATCHB"),                             # 5
                 D(A2, "Y", "0000000010{"),                  # 6
                 T(1, [A2], "00000000000010{"),               # 7
                 "X garbage",                                 # 8
                 "H" + "1" * 80,                              # 9
                 H(bid="BATCHA"),                             # 10
                 D(A3, "Z", "0000000010{")]                  # 11
        res = read(lines)
        self.assertEqual(res.errors, [(1, "sequence"), (2, "sequence"), (8, "type"), (9, "length")])
        a, b, a2 = res.batches
        self.assertEqual((a.batch_id, a.status, a.errors, [e.line for e in a.entries]),
                         ("BATCHA", "rejected", [(3, "missing-trailer")], [4]))
        self.assertEqual((b.batch_id, b.status, b.errors), ("BATCHB", "accepted", []))
        self.assertEqual((a2.batch_id, a2.status, a2.errors, [e.line for e in a2.entries]),
                         ("BATCHA", "rejected", [(10, "duplicate-id"), (10, "missing-trailer")], [11]))

    def test_errors_inside_batch(self):
        lines = [H(), "d" + D(A1, "X", "0000000010{")[1:], D(A1, "X", "0000000010{").ljust(80) + "x",
                 D(A1, "X", "0000000010{"), T(1, [A1], "00000000000010{")]
        b = read(lines).batches[0]
        self.assertEqual(b.errors, [(2, "type"), (3, "length")])
        self.assertEqual([e.line for e in b.entries], [4])

    def test_exact_width(self):
        rec = D(A1, "X", "0000000010{").ljust(80, "#")
        self.assertEqual(len(rec), 80)
        b = read([H(), rec, T(1, [A1], "00000000000010{")]).batches[0]
        self.assertEqual(b.errors, [])

    def test_bad_header(self):
        lines = [H("20240230", "batch1", "EU1"),
                 D(A1, "X", "0000000010{"),
                 D(A2, "Y", "0000000010{", "19990101"),
                 T(2, [A1, A2], "00000000000020{"),
                 H("20240301", "BATCH9", "eur"),
                 T(0),
                 H("2024030X", "BATCH9", "EUR"),
                 T(0)]
        res = read(lines)
        b1, b2, b3 = res.batches
        self.assertEqual((b1.batch_id, b1.date, b1.currency, b1.status), (None, None, None, "rejected"))
        self.assertEqual(b1.errors, [(1, "header")])
        self.assertEqual([(e.line, e.value_date) for e in b1.entries], [(2, None), (3, date(1999, 1, 1))])
        self.assertEqual((b2.batch_id, b2.date, b2.currency, b2.errors),
                         ("BATCH9", date(2024, 3, 1), None, [(5, "header")]))
        self.assertEqual((b3.batch_id, b3.date, b3.errors), ("BATCH9", None, [(7, "header"), (7, "duplicate-id")]))

    def test_empty(self):
        res = read_file("")
        self.assertEqual((res.batches, res.errors), ([], []))


if __name__ == "__main__":
    unittest.main()
