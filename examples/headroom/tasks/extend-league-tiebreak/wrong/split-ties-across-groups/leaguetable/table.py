"""Turning results into ranked standings rows."""

from itertools import groupby

from .models import Row

FORM_LENGTH = 5


def build_rows(teams, matches, results, scoring, deductions=None, fair_play=None):
    """Accumulate one ``Row`` per team from the results of ``matches``.

    ``matches`` must already be in chronological order (round, then scheduling order);
    unplayed matches (no entry in ``results``) are skipped. ``scoring`` is
    ``(win, draw, loss)`` points.
    """
    deductions = deductions or {}
    fair_play = fair_play or {}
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
            if team == match.away and not result.awarded:
                row.away_goals += result.away_goals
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
        row = rows[team]
        row.form = "".join(outcomes[-FORM_LENGTH:])
        row.deducted = deductions.get(team, 0)
        row.points -= row.deducted
        row.fair_play = fair_play.get(team, 0)
    return rows


def _mini_keys(teams, matches, results, scoring):
    win, draw, loss = scoring
    stats = {t: [0, 0, 0, 0] for t in teams}  # points, gd, gf, away goals
    for match in matches:
        if match.home not in stats or match.away not in stats:
            continue
        result = results.get(match.id)
        if result is None:
            continue
        for team in match.teams():
            s = stats[team]
            gf = result.goals_for(match, team)
            ga = result.goals_against(match, team)
            outcome = result.outcome_for(match, team)
            s[0] += win if outcome == "W" else draw if outcome == "D" else loss
            s[1] += gf - ga
            s[2] += gf
            if team == match.away and not result.awarded:
                s[3] += gf
    return {t: tuple(-v for v in s) for t, s in stats.items()}


def _overall_key(row):
    return (-row.goal_difference, -row.goals_for, -row.away_goals, row.fair_play, row.team)


def _order_tied(tied, rows, matches, results, scoring):
    if len(tied) < 2:
        return list(tied)
    keys = _mini_keys(tied, matches, results, scoring)
    ordered = sorted(tied, key=keys.__getitem__)
    subsets = [list(g) for _, g in groupby(ordered, key=keys.__getitem__)]
    if len(subsets) == 1:
        return sorted(tied, key=lambda t: _overall_key(rows[t]))
    out = []
    for subset in subsets:
        out.extend(_order_tied(subset, rows, matches, results, scoring))
    return out


def rank(rows, matches=(), results=None, scoring=(3, 1, 0), groups=None):
    """Return the rows best first, with ``position`` set to 1, 2, 3, ...

    ``rows`` maps team -> Row. ``groups`` (a list of team lists) restricts tie sets to one
    group and orders the groups one after another.
    """
    results = results or {}
    if groups is None:
        partitions = [list(rows)]
    else:
        partitions = groups
    ordered = []
    by_points = sorted(rows, key=lambda t: -rows[t].points)
    overall = []
    for _, tied in groupby(by_points, key=lambda t: rows[t].points):
        overall.extend(_order_tied(list(tied), rows, matches, results, scoring))
    for number, members in enumerate(partitions, start=1):
        for team in overall:
            if team in members:
                row = rows[team]
                if groups is not None:
                    row.group = number
                ordered.append(row)
    for position, row in enumerate(ordered, start=1):
        row.position = position
    return ordered
