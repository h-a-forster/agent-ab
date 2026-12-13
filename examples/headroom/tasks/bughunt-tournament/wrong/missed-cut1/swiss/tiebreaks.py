"""Tiebreak scores. Only games played over the board count; byes and forfeits do not."""

RESULTS = {
    # code: (white points, black points, played over the board)
    "1-0": (1.0, 0.0, True),
    "0-1": (0.0, 1.0, True),
    "1/2-1/2": (0.5, 0.5, True),
    "+/-": (1.0, 0.0, False),
    "-/+": (0.0, 1.0, False),
    "-/-": (0.0, 0.0, False),
}


def played_games(games):
    """The over-the-board games among ``games`` (``(opponent, my_points, played)`` tuples)."""
    return [(opp, pts) for opp, pts, played in games if played]


def buchholz(games, scores):
    return sum(scores[opp] for opp, _ in played_games(games))


def buchholz_cut1(games, scores):
    opp_scores = [scores[opp] for opp, _ in played_games(games)]
    if not opp_scores:
        return 0.0
    lowest = min(opp_scores)
    return sum(s for s in opp_scores if s != lowest)


def sonneborn_berger(games, scores):
    total = 0.0
    for opp, pts in played_games(games):
        if pts == 1.0:
            total += scores[opp]
        elif pts == 0.5:
            total += scores[opp] / 2
    return total


def wins(games):
    return sum(1 for _, pts in played_games(games) if pts == 1.0)
