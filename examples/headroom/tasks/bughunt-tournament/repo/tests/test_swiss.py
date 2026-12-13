import unittest

from swiss import (Entrant, PairingError, Tournament, TournamentError, allocate_colours, choose_bye, pair,
                   pairing_order)


def field(n):
    t = Tournament()
    for i in range(n):
        t.add_player(f"p{i + 1}", rating=2000 - 50 * i)
    return t


class PairingTests(unittest.TestCase):
    def test_order(self):
        es = [Entrant("a", 1.0, 1500), Entrant("b", 2.0, 1400), Entrant("c", 1.0, 1600)]
        self.assertEqual([e.pid for e in pairing_order(es)], ["b", "c", "a"])

    def test_round_one(self):
        t = field(4)
        rnd = t.pair_next_round()
        self.assertEqual(rnd.number, 1)
        self.assertEqual(rnd.boards, (("p1", "p2"), ("p3", "p4")))
        self.assertIsNone(rnd.bye)

    def test_bye_round_one(self):
        t = field(5)
        rnd = t.pair_next_round()
        self.assertEqual(rnd.bye, "p5")
        self.assertEqual(t.score("p5"), 1.0)

    def test_round_two_avoids_rematch(self):
        t = field(4)
        t.pair_next_round()
        t.record(1, "p1", "1-0")
        t.record(1, "p3", "0-1")
        rnd = t.pair_next_round()
        self.assertEqual(rnd.boards, (("p4", "p1"), ("p2", "p3")))

    def test_backtracking(self):
        es = [Entrant("a", 2.0, 10, opponents=frozenset({"b"})), Entrant("b", 2.0, 5, opponents=frozenset({"a"})),
              Entrant("c", 1.0, opponents=frozenset({"d"})), Entrant("d", 0.0, opponents=frozenset({"c"}))]
        boards, bye = pair(es, 3)
        self.assertEqual(sorted(map(sorted, boards)), [["a", "c"], ["b", "d"]])
        with self.assertRaises(PairingError):
            pair([Entrant("a", opponents=frozenset({"b"})), Entrant("b", opponents=frozenset({"a"}))], 2)

    def test_colours(self):
        hi, lo = Entrant("hi", colours="W"), Entrant("lo", colours="B")
        self.assertEqual(allocate_colours(hi, lo, 2), (lo, hi))
        hi, lo = Entrant("hi", colours="-"), Entrant("lo", colours="-")
        self.assertEqual(allocate_colours(hi, lo, 2), (lo, hi))
        self.assertEqual(allocate_colours(hi, lo, 3), (hi, lo))

    def test_choose_bye(self):
        es = [Entrant("a", byes=0), Entrant("b", byes=1)]
        self.assertEqual(choose_bye(es).pid, "a")


class StandingsTests(unittest.TestCase):
    def test_tiebreaks(self):
        t = field(4)
        t.pair_next_round()
        t.record(1, "p1", "1-0")
        t.record(1, "p3", "1/2-1/2")
        t.pair_next_round()
        t.record(2, "p3", "0-1")
        t.record(2, "p2", "1-0")
        self.assertEqual(t.score("p1"), 2.0)
        tb = t.tiebreaks("p1")
        self.assertEqual(tb["buchholz"], 1.5)
        self.assertEqual(tb["sonneborn_berger"], 1.5)
        self.assertEqual(tb["wins"], 2)
        self.assertEqual([s.pid for s in t.standings()], ["p1", "p2", "p3", "p4"])

    def test_errors(self):
        t = field(2)
        t.pair_next_round()
        with self.assertRaises(TournamentError):
            t.pair_next_round()
        with self.assertRaises(TournamentError):
            t.add_player("late")
        with self.assertRaises(TournamentError):
            t.record(1, "p2", "1-0")


if __name__ == "__main__":
    unittest.main()
