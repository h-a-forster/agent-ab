"""Plain data objects shared by the other modules."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Match:
    """A scheduled fixture. ``id`` is unique within a league; ``round`` starts at 1."""

    id: str
    round: int
    home: str
    away: str

    def teams(self):
        return (self.home, self.away)

    def involves(self, team):
        return team == self.home or team == self.away


@dataclass(frozen=True)
class Result:
    """The final score of a match."""

    home_goals: int
    away_goals: int
    awarded: bool = False

    @property
    def double_forfeit(self):
        return self.awarded and self.home_goals == 0 and self.away_goals == 0

    def goals_for(self, match, team):
        return self.home_goals if team == match.home else self.away_goals

    def goals_against(self, match, team):
        return self.away_goals if team == match.home else self.home_goals

    def outcome_for(self, match, team):
        """'W', 'D' or 'L' from ``team``'s point of view."""
        if self.double_forfeit:
            return "L"
        mine = self.goals_for(match, team)
        theirs = self.goals_against(match, team)
        if mine > theirs:
            return "W"
        if mine < theirs:
            return "L"
        return "D"


@dataclass
class Row:
    """One line of the standings table. Built fresh by every ``standings()`` call."""

    team: str
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0
    position: int = 0
    form: str = ""
    away_goals: int = 0
    fair_play: int = 0
    deducted: int = 0
    group: object = None

    @property
    def goal_difference(self):
        return self.goals_for - self.goals_against
