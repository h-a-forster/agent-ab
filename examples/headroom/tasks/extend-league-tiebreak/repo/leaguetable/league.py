"""The ``League``: teams, fixtures, results and the derived standings."""

from .errors import LeagueError
from .fixtures import round_robin
from .models import Match, Result
from .render import render_table
from .scores import check_goals, parse_score
from .table import build_rows, rank


def _check_points(name, value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} points must be an int")
    return value


class League:
    """A single league competition.

    ``teams`` is a sequence of at least two distinct, non-empty team names. ``win``,
    ``draw`` and ``loss`` are the points awarded per match.
    """

    def __init__(self, teams, *, win=3, draw=1, loss=0):
        teams = tuple(teams)
        if len(teams) < 2:
            raise LeagueError("a league needs at least two teams")
        for team in teams:
            if not isinstance(team, str) or not team:
                raise LeagueError(f"bad team name: {team!r}")
        if len(set(teams)) != len(teams):
            raise LeagueError("duplicate team names")
        self.teams = teams
        self.scoring = (_check_points("win", win), _check_points("draw", draw),
                        _check_points("loss", loss))
        self._matches = {}
        self._results = {}

    # -- fixtures -------------------------------------------------------------------

    def add_match(self, match_id, round, home, away):
        """Schedule one match and return it."""
        if not isinstance(match_id, str) or not match_id:
            raise LeagueError("match id must be a non-empty string")
        if match_id in self._matches:
            raise LeagueError(f"duplicate match id {match_id!r}")
        if isinstance(round, bool) or not isinstance(round, int) or round < 1:
            raise LeagueError("round must be an int >= 1")
        for team in (home, away):
            if team not in self.teams:
                raise LeagueError(f"unknown team {team!r}")
        if home == away:
            raise LeagueError("a team cannot play itself")
        match = Match(match_id, round, home, away)
        self._matches[match_id] = match
        return match

    def schedule(self, double=False):
        """Add a full round robin after the last scheduled round; return the new matches."""
        first = max((m.round for m in self._matches.values()), default=0) + 1
        new = round_robin(self.teams, double=double, first_round=first)
        clash = [m.id for m in new if m.id in self._matches]
        if clash:
            raise LeagueError(f"match ids already used: {clash}")
        for m in new:
            self._matches[m.id] = m
        return new

    def match(self, match_id):
        return self._matches[match_id]

    def matches(self, round=None):
        """Scheduled matches in chronological order: by round, then scheduling order."""
        ordered = sorted(self._matches.values(), key=lambda m: m.round)
        if round is not None:
            ordered = [m for m in ordered if m.round == round]
        return ordered

    def pending(self):
        """Scheduled matches without a result, chronologically."""
        return [m for m in self.matches() if m.id not in self._results]

    # -- results --------------------------------------------------------------------

    def record(self, match_id, home_goals, away_goals, *, overwrite=False):
        """Store the score of a scheduled match.

        Raises ``KeyError`` for an unknown match, ``TypeError``/``ValueError`` for bad goal
        counts, and ``LeagueError`` if the match already has a result and ``overwrite`` is
        false.
        """
        match = self._matches[match_id]
        check_goals(home_goals, "home goals")
        check_goals(away_goals, "away goals")
        if match.id in self._results and not overwrite:
            raise LeagueError(f"match {match_id!r} already has a result")
        self._results[match.id] = Result(home_goals, away_goals)

    def record_score(self, match_id, text, *, overwrite=False):
        """``record`` with a score string such as ``"2-1"``."""
        home_goals, away_goals = parse_score(text)
        self.record(match_id, home_goals, away_goals, overwrite=overwrite)

    def clear(self, match_id):
        """Forget the result of a match (``KeyError`` if it has none)."""
        self._matches[match_id]
        del self._results[match_id]

    def result(self, match_id):
        """The ``Result`` of a scheduled match, or ``None`` if it has not been played."""
        self._matches[match_id]
        return self._results.get(match_id)

    # -- standings ------------------------------------------------------------------

    def standings(self):
        """Fresh ``Row`` objects for every team, best first, positions 1..n."""
        rows = build_rows(self.teams, self.matches(), self._results, self.scoring)
        return rank(rows.values())

    def table_text(self):
        return render_table(self.standings())
