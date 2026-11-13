"""A Swiss-system tournament: players, rounds, results and standings."""

from dataclasses import dataclass

from .errors import TournamentError
from .ordering import order_players
from .pairing import Entrant, pair
from .tiebreaks import RESULTS, buchholz, buchholz_cut1, sonneborn_berger, wins


@dataclass(frozen=True)
class Round:
    number: int
    boards: tuple
    bye: object


@dataclass(frozen=True)
class Standing:
    rank: int
    pid: str
    score: float
    buchholz_cut1: float
    buchholz: float
    sonneborn_berger: float
    wins: int
    rating: int


class Tournament:
    def __init__(self, bye_points=1.0):
        if bye_points not in (0, 0.5, 1):
            raise TournamentError("bye_points must be 0, 0.5 or 1")
        self.bye_points = float(bye_points)
        self._ratings = {}
        self._withdrawn = set()
        self._rounds = []
        self._results = []          # one dict per round: white pid -> result code

    # ----------------------------------------------------------------- players
    def add_player(self, pid, rating=0):
        if self._rounds:
            raise TournamentError("players can only be added before round 1")
        if not isinstance(pid, str) or not pid:
            raise TournamentError("pid must be a non-empty string")
        if pid in self._ratings:
            raise TournamentError(f"duplicate player {pid!r}")
        if isinstance(rating, bool) or not isinstance(rating, int) or rating < 0:
            raise TournamentError("rating must be an int >= 0")
        self._ratings[pid] = rating

    def withdraw(self, pid):
        self._check_player(pid)
        self._withdrawn.add(pid)

    @property
    def players(self):
        return list(self._ratings)

    @property
    def rounds(self):
        return list(self._rounds)

    def _check_player(self, pid):
        if pid not in self._ratings:
            raise TournamentError(f"unknown player {pid!r}")

    # ----------------------------------------------------------------- rounds
    def pair_next_round(self):
        if self._rounds and len(self._results[-1]) < len(self._rounds[-1].boards):
            raise TournamentError("the previous round has missing results")
        active = [self.entrant(pid) for pid in self._ratings if pid not in self._withdrawn]
        if len(active) < 2:
            raise TournamentError("need at least two active players")
        number = len(self._rounds) + 1
        boards, bye = pair(active, number)
        rnd = Round(number, tuple(boards), bye)
        self._rounds.append(rnd)
        self._results.append({})
        return rnd

    def record(self, round_no, white, result):
        if not isinstance(round_no, int) or not 1 <= round_no <= len(self._rounds):
            raise TournamentError(f"round {round_no!r} has not been paired")
        if result not in RESULTS:
            raise TournamentError(f"unknown result {result!r}")
        boards = self._rounds[round_no - 1].boards
        if white not in {w for w, _ in boards}:
            raise TournamentError(f"{white!r} is not white in round {round_no}")
        self._results[round_no - 1][white] = result

    # ---------------------------------------------------------------- history
    def games(self, pid):
        """``(round, opponent, colour, points, played)`` for each paired game of ``pid`` with a result."""
        self._check_player(pid)
        out = []
        for rnd, results in zip(self._rounds, self._results):
            for white, black in rnd.boards:
                if pid not in (white, black) or white not in results:
                    continue
                wp, bp, played = RESULTS[results[white]]
                if pid == white:
                    out.append((rnd.number, black, "W", wp, played))
                else:
                    out.append((rnd.number, white, "B", bp, played))
        return out

    def score(self, pid):
        total = sum(points for _, _, _, points, _ in self.games(pid))
        total += self.bye_points * sum(1 for rnd in self._rounds if rnd.bye == pid)
        return float(total)

    def entrant(self, pid):
        """The pairing state of ``pid`` before the next round."""
        self._check_player(pid)
        colours = []
        for rnd in self._rounds:
            colour = "-"
            for white, black in rnd.boards:
                if pid == white:
                    colour = "W"
                elif pid == black:
                    colour = "B"
            colours.append(colour)
        opponents = frozenset(opp for _, opp, _, _, played in self.games(pid) if played)
        byes = 1 if self._rounds and self._rounds[-1].bye == pid else 0
        return Entrant(pid, self.score(pid), self._ratings[pid], "".join(colours), opponents, byes)

    # --------------------------------------------------------------- standings
    def tiebreaks(self, pid):
        scores = {p: self.score(p) for p in self._ratings}
        games = [(opp, pts, played) for _, opp, _, pts, played in self.games(pid)]
        return {
            "buchholz_cut1": float(buchholz_cut1(games, scores)),
            "buchholz": float(buchholz(games, scores)),
            "sonneborn_berger": float(sonneborn_berger(games, scores)),
            "wins": wins(games),
        }

    def standings(self):
        rows = []
        for pid in self._ratings:
            tb = self.tiebreaks(pid)
            rows.append((pid, self.score(pid), tb))
        ordered = order_players(
            rows,
            lambda r: (r[1], r[2]["buchholz_cut1"], r[2]["buchholz"], r[2]["sonneborn_berger"],
                       r[2]["wins"], self._ratings[r[0]]),
            lambda r: r[0])
        return [Standing(rank, pid, score, tb["buchholz_cut1"], tb["buchholz"], tb["sonneborn_berger"],
                         tb["wins"], self._ratings[pid])
                for rank, (pid, score, tb) in enumerate(ordered, 1)]
