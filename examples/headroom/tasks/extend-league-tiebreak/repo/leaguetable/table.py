"""Turning results into ranked standings rows."""

from .models import Row

FORM_LENGTH = 5


def build_rows(teams, matches, results, scoring):
    """Accumulate one ``Row`` per team from the results of ``matches``.

    ``matches`` must already be in chronological order (round, then scheduling order);
    unplayed matches (no entry in ``results``) are skipped. ``scoring`` is
    ``(win, draw, loss)`` points.
    """
    win, draw, loss = scoring
    rows = {team: Row(team) for team in teams}
    history = {team: [] for team in teams}
    for match in matches:
        result = results.get(match.id)
        if result is None:
            continue
        for team in match.teams():
            row = rows[team]
            outcome = result.outcome_for(match, team)
            row.played += 1
            row.goals_for += result.goals_for(match, team)
            row.goals_against += result.goals_against(match, team)
            if outcome == "W":
                row.won += 1
                row.points += win
            elif outcome == "D":
                row.drawn += 1
                row.points += draw
            else:
                row.lost += 1
                row.points += loss
            history[team].append(outcome)
    for team, outcomes in history.items():
        rows[team].form = "".join(outcomes[-FORM_LENGTH:])
    return rows


def sort_key(row):
    return (-row.points, -row.goal_difference, -row.goals_for, row.team)


def rank(rows):
    """Return the rows best first, with ``position`` set to 1, 2, 3, ..."""
    ordered = sorted(rows, key=sort_key)
    for position, row in enumerate(ordered, start=1):
        row.position = position
    return ordered
