import unittest

from swiss import (RESULTS, Entrant, PairingError, Standing, Tournament, TournamentError, allocate_colours,
                   choose_bye, colour_difference, last_colour, pair, pairing_order)


def field(n, bye_points=1.0):
    t = Tournament(bye_points=bye_points)
    for i in range(n):
        t.add_player(f"p{i + 1}", rating=2000 - 50 * i)
    return t


def play(t, outcomes):
    """Pair the next round and record results given colour-independently.

    ``outcomes`` maps ``frozenset({a, b})`` to a winner pid, ``"draw"``, ``("forfeit", winner)``
    or ``"double"``.
    """
    rnd = t.pair_next_round()
    for white, black in rnd.boards:
        out = outcomes[frozenset((white, black))]
        if out == "draw":
            code = "1/2-1/2"
        elif out == "double":
            code = "-/-"
        elif isinstance(out, tuple):
            code = "+/-" if out[1] == white else "-/+"
        else:
            code = "1-0" if out == white else "0-1"
        t.record(rnd.number, white, code)
    return rnd


def P(a, b):
    return frozenset((a, b))


def scenario_a():
    """Six players, three rounds, with a forfeit in rounds 1 and 3."""
    t = field(6)
    r1 = play(t, {P("p1", "p2"): "p1", P("p3", "p4"): "draw", P("p5", "p6"): ("forfeit", "p5")})
    r2 = play(t, {P("p1", "p5"): "p1", P("p2", "p3"): "p2", P("p4", "p6"): "draw"})
    r3 = play(t, {P("p1", "p4"): "p1", P("p2", "p5"): "draw", P("p3", "p6"): ("forfeit", "p6")})
    return t, (r1, r2, r3)


def scenario_c():
    """Five players: p5 gets the round-1 bye, p4 the round-2 bye."""
    t = field(5)
    r1 = play(t, {P("p1", "p2"): "p1", P("p3", "p4"): "p3"})
    r2 = play(t, {P("p1", "p3"): "p1", P("p2", "p5"): "p2"})
    return t, (r1, r2)


# ------------------------------------------------------------------ bug 1: byes from all earlier rounds
class ByeHistory(unittest.TestCase):
    def test_entrant_counts_all_byes(self):
        t, (r1, r2) = scenario_c()
        self.assertEqual((r1.bye, r2.bye), ("p5", "p4"))
        self.assertEqual(t.entrant("p5").byes, 1)
        self.assertEqual(t.entrant("p4").byes, 1)
        self.assertEqual(t.entrant("p3").byes, 0)

    def test_no_second_bye(self):
        t, _ = scenario_c()
        r3 = t.pair_next_round()
        self.assertEqual(r3.bye, "p3")
        self.assertEqual(r3.boards, (("p5", "p1"), ("p4", "p2")))

    def test_three_players(self):
        t = field(3)
        r1 = play(t, {P("p1", "p2"): "p1"})
        r2 = play(t, {P("p1", "p3"): "p1"})
        self.assertEqual((r1.bye, r2.bye), ("p3", "p2"))
        r3 = t.pair_next_round()
        self.assertEqual(r3.bye, "p1")
        self.assertEqual(r3.boards, (("p2", "p3"),))
        self.assertEqual(t.score("p1"), 3.0)

    def test_two_byes_counted(self):
        t = Tournament(bye_points=0.5)
        t.add_player("a", 100)
        t.add_player("b", 50)
        t.add_player("c", 10)
        byes = []
        for _ in range(3):
            rnd = t.pair_next_round()
            byes.append(rnd.bye)
            for white, _black in rnd.boards:
                t.record(rnd.number, white, "1/2-1/2")
        self.assertEqual([t.entrant(p).byes for p in "abc"], [1, 1, 1])
        self.assertEqual(byes, ["c", "b", "a"])
        self.assertEqual([t.score(p) for p in "abc"], [1.5, 1.5, 1.5])


# ------------------------------------------------------------------ bug 2: Buchholz Cut-1 removes one value
class CutOne(unittest.TestCase):
    def test_symptom(self):
        t = field(4)
        play(t, {P("p1", "p2"): "draw", P("p3", "p4"): "draw"})
        play(t, {P("p1", "p3"): "draw", P("p2", "p4"): "draw"})
        play(t, {P("p1", "p4"): "draw", P("p2", "p3"): "draw"})
        tb = t.tiebreaks("p1")
        self.assertEqual(tb["buchholz"], 4.5)
        self.assertEqual(tb["buchholz_cut1"], 3.0)
        self.assertEqual([s.buchholz_cut1 for s in t.standings()], [3.0, 3.0, 3.0, 3.0])

    def test_scenario_values(self):
        t, _ = scenario_a()
        tb = t.tiebreaks("p4")        # opponents p3 0.5, p6 1.5, p1 3
        self.assertEqual(tb["buchholz"], 5.0)
        self.assertEqual(tb["buchholz_cut1"], 4.5)

    def test_all_equal_opponents(self):
        t = field(4)
        play(t, {P("p1", "p2"): "draw", P("p3", "p4"): "draw"})
        self.assertEqual(t.tiebreaks("p1")["buchholz"], 0.5)
        self.assertEqual(t.tiebreaks("p1")["buchholz_cut1"], 0.0)
        play(t, {P("p1", "p3"): "draw", P("p2", "p4"): "draw"})
        self.assertEqual(t.tiebreaks("p1")["buchholz"], 2.0)
        self.assertEqual(t.tiebreaks("p1")["buchholz_cut1"], 1.0)

    def test_standings_use_cut1(self):
        t, _ = scenario_a()
        rows = {s.pid: s for s in t.standings()}
        self.assertEqual(rows["p4"].buchholz_cut1, 4.5)
        self.assertEqual(rows["p1"].buchholz_cut1, 3.0)
        self.assertEqual(rows["p2"].buchholz_cut1, 4.5)

    def test_no_played_games(self):
        t = field(2)
        play(t, {P("p1", "p2"): ("forfeit", "p1")})
        self.assertEqual(t.tiebreaks("p1"), {"buchholz_cut1": 0.0, "buchholz": 0.0, "sonneborn_berger": 0.0,
                                             "wins": 0})


# ------------------------------------------------------------------ bug 3: forfeits excluded from Sonneborn-Berger
class SonnebornBerger(unittest.TestCase):
    def test_symptom(self):
        t, _ = scenario_a()
        self.assertEqual(t.score("p6"), 1.5)
        self.assertEqual(t.tiebreaks("p6"), {"buchholz_cut1": 0.0, "buchholz": 1.0, "sonneborn_berger": 0.5,
                                             "wins": 0})

    def test_forfeit_win_round_one(self):
        t, _ = scenario_a()
        self.assertEqual(t.tiebreaks("p5")["sonneborn_berger"], 0.75)
        self.assertEqual(t.tiebreaks("p5")["buchholz"], 4.5)

    def test_forfeit_win_excluded(self):
        t = Tournament()
        for pid, rating in (("a", 1000), ("b", 900), ("c", 800), ("d", 700)):
            t.add_player(pid, rating)
        play(t, {P("a", "b"): ("forfeit", "a"), P("c", "d"): "c"})
        play(t, {P("a", "c"): "draw", P("b", "d"): "b"})
        # a: 1.5, c: 1.5, b: 1, d: 0. a has one played game (c), c has two (d, a).
        self.assertEqual(t.tiebreaks("a")["sonneborn_berger"], 0.75)
        self.assertEqual(t.tiebreaks("c")["sonneborn_berger"], 0.75)
        self.assertEqual([s.pid for s in t.standings()], ["c", "a", "b", "d"])

    def test_standing_rows(self):
        t, _ = scenario_a()
        self.assertEqual(t.standings(), [
            Standing(1, "p1", 3.0, 3.0, 4.0, 4.0, 3, 2000),
            Standing(2, "p2", 1.5, 4.5, 5.0, 1.25, 1, 1950),
            Standing(3, "p5", 1.5, 3.0, 4.5, 0.75, 0, 1800),
            Standing(4, "p6", 1.5, 0.0, 1.0, 0.5, 0, 1750),
            Standing(5, "p4", 1.0, 4.5, 5.0, 1.0, 0, 1850),
            Standing(6, "p3", 0.5, 1.5, 2.5, 0.5, 0, 1900),
        ])


# ------------------------------------------------------------------ bug 4: most recent colour
class LastColour(unittest.TestCase):
    def test_last_colour(self):
        self.assertEqual(last_colour(Entrant("x", colours="WB")), "B")
        self.assertEqual(last_colour(Entrant("x", colours="BW-")), "W")
        self.assertEqual(last_colour(Entrant("x", colours="B--")), "B")
        self.assertIsNone(last_colour(Entrant("x", colours="--")))
        self.assertIsNone(last_colour(Entrant("x")))

    def test_allocation_rule_two(self):
        hi, lo = Entrant("hi", colours="WB"), Entrant("lo", colours="BW")
        self.assertEqual(allocate_colours(hi, lo, 3), (hi, lo))
        self.assertEqual(allocate_colours(hi, lo, 4), (hi, lo))
        hi, lo = Entrant("hi", colours="BW"), Entrant("lo", colours="WB")
        self.assertEqual(allocate_colours(hi, lo, 3), (lo, hi))

    def test_allocation_skips_unpaired_rounds(self):
        hi, lo = Entrant("hi", colours="WB-"), Entrant("lo", colours="B-W")
        self.assertEqual(allocate_colours(hi, lo, 4), (hi, lo))
        self.assertEqual(allocate_colours(lo, hi, 4), (hi, lo))

    def test_tournament_round_three(self):
        _, (r1, r2, r3) = scenario_a()
        self.assertEqual(r1.boards, (("p1", "p2"), ("p3", "p4"), ("p5", "p6")))
        self.assertEqual(r2.boards, (("p5", "p1"), ("p2", "p3"), ("p6", "p4")))
        self.assertEqual(r3.boards, (("p4", "p1"), ("p2", "p5"), ("p3", "p6")))

    def test_rules_one_and_three(self):
        hi, lo = Entrant("hi", colours="WW"), Entrant("lo", colours="WB")
        self.assertEqual(allocate_colours(hi, lo, 3), (lo, hi))
        hi, lo = Entrant("hi", colours="BB-"), Entrant("lo", colours="WB-")
        self.assertEqual(allocate_colours(hi, lo, 4), (hi, lo))
        hi, lo = Entrant("hi", colours="WB"), Entrant("lo", colours="--")
        self.assertEqual(allocate_colours(hi, lo, 3), (hi, lo))
        self.assertEqual(allocate_colours(hi, lo, 4), (lo, hi))
        self.assertEqual(colour_difference(Entrant("x", colours="W-WB")), 1)


# ------------------------------------------------------------------ bug 5: pid ascending on ties
class PidTieBreak(unittest.TestCase):
    def test_pairing_order(self):
        es = [Entrant("d"), Entrant("b"), Entrant("c"), Entrant("a")]
        self.assertEqual([e.pid for e in pairing_order(es)], ["a", "b", "c", "d"])
        es = [Entrant("b", 1.0, 5), Entrant("a", 1.0, 5), Entrant("c", 1.0, 7), Entrant("z", 1.5, 0)]
        self.assertEqual([e.pid for e in pairing_order(es)], ["z", "c", "a", "b"])

    def test_round_one_boards(self):
        t = Tournament()
        for pid in ("d", "c", "b", "a"):
            t.add_player(pid)
        self.assertEqual(t.pair_next_round().boards, (("a", "b"), ("c", "d")))

    def test_bye_on_ties(self):
        t = Tournament()
        for pid in ("c", "a", "b"):
            t.add_player(pid, 1500)
        rnd = t.pair_next_round()
        self.assertEqual(rnd.bye, "c")
        self.assertEqual(rnd.boards, (("a", "b"),))
        boards, bye = pair([Entrant("x"), Entrant("y"), Entrant("w")], 1)
        self.assertEqual((boards, bye), ([("w", "x")], "y"))

    def test_standings_ties(self):
        t = Tournament()
        for pid in ("m", "k", "z", "a"):
            t.add_player(pid, 1200)
        self.assertEqual([s.pid for s in t.standings()], ["a", "k", "m", "z"])
        self.assertEqual([s.rank for s in t.standings()], [1, 2, 3, 4])
        play(t, {P("a", "k"): "draw", P("m", "z"): "draw"})
        self.assertEqual([s.pid for s in t.standings()], ["a", "k", "m", "z"])


# ------------------------------------------------------------------ regression
class Regression(unittest.TestCase):
    def test_scores_and_games(self):
        t, _ = scenario_a()
        self.assertEqual({p: t.score(p) for p in ("p1", "p2", "p3", "p4", "p5", "p6")},
                         {"p1": 3.0, "p2": 1.5, "p3": 0.5, "p4": 1.0, "p5": 1.5, "p6": 1.5})
        self.assertEqual(t.games("p6"), [(1, "p5", "B", 0.0, False), (2, "p4", "W", 0.5, True),
                                         (3, "p3", "B", 1.0, False)])

    def test_forfeit_is_not_a_meeting(self):
        t, _ = scenario_a()
        self.assertEqual(t.entrant("p5").opponents, frozenset({"p1", "p2"}))
        self.assertEqual(t.entrant("p6").colours, "BWB")
        self.assertEqual(t.entrant("p6").opponents, frozenset({"p4"}))

    def test_backtracking(self):
        es = [Entrant("a", 2.0, 10, opponents=frozenset({"b", "c"})), Entrant("b", 2.0, 5),
              Entrant("c", 1.0, 0, opponents=frozenset({"a"})), Entrant("d", 0.0, 0, opponents=frozenset({"b"}))]
        boards, bye = pair(es, 1)
        self.assertEqual(boards, [("a", "d"), ("b", "c")])
        self.assertIsNone(bye)
        with self.assertRaises(PairingError):
            pair([Entrant("a", opponents=frozenset({"b", "c", "d"})), Entrant("b"), Entrant("c"), Entrant("d")], 2)

    def test_choose_bye_all_had_one(self):
        es = [Entrant("a", byes=1), Entrant("b", byes=2), Entrant("c", byes=1)]
        self.assertEqual(choose_bye(es).pid, "c")
        es = [Entrant("a", byes=0), Entrant("b", byes=1), Entrant("c", byes=1)]
        self.assertEqual(choose_bye(es).pid, "a")

    def test_withdraw(self):
        t = field(4)
        play(t, {P("p1", "p2"): "p1", P("p3", "p4"): "p3"})
        t.withdraw("p4")
        rnd = play(t, {P("p1", "p3"): "p3"})
        self.assertEqual(rnd.bye, "p2")
        self.assertEqual(rnd.boards, (("p3", "p1"),))
        self.assertEqual([s.pid for s in t.standings()], ["p3", "p1", "p2", "p4"])
        self.assertEqual(t.tiebreaks("p3")["buchholz"], 1.0)
        self.assertEqual(t.score("p2"), 1.0)

    def test_double_forfeit_and_bye_points(self):
        t = field(3, bye_points=0.5)
        play(t, {P("p1", "p2"): "double"})
        self.assertEqual((t.score("p1"), t.score("p2"), t.score("p3")), (0.0, 0.0, 0.5))
        self.assertEqual(RESULTS["-/-"], (0.0, 0.0, False))
        self.assertEqual(t.entrant("p1").opponents, frozenset())

    def test_record_rules(self):
        t = field(4)
        rnd = t.pair_next_round()
        white = rnd.boards[0][0]
        t.record(1, white, "1-0")
        t.record(1, white, "0-1")
        self.assertEqual(t.score(white), 0.0)
        with self.assertRaises(TournamentError):
            t.record(1, white, "2-0")
        with self.assertRaises(TournamentError):
            t.record(2, white, "1-0")
        with self.assertRaises(TournamentError):
            t.pair_next_round()
        with self.assertRaises(TournamentError):
            Tournament(bye_points=2)
        t2 = Tournament()
        t2.add_player("solo")
        with self.assertRaises(TournamentError):
            t2.pair_next_round()


if __name__ == "__main__":
    unittest.main()
