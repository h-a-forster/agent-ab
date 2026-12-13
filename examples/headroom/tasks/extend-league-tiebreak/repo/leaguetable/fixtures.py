"""Round-robin fixture generation (circle method)."""

from .errors import LeagueError
from .models import Match


def _pairings(teams):
    """Rounds of (home, away) pairs for a single round robin.

    The first team stays fixed while the others rotate; a ``None`` slot is the bye when the
    number of teams is odd. Venues alternate so that no team is at home much more often
    than away.
    """
    slots = list(teams) + ([None] if len(teams) % 2 else [])
    n = len(slots)
    fixed, rotating = slots[0], slots[1:]
    rounds = []
    for r in range(n - 1):
        current = [fixed] + rotating
        pairs = []
        for i in range(n // 2):
            a, b = current[i], current[n - 1 - i]
            if a is None or b is None:
                continue
            if (i == 0 and r % 2 == 1) or (i > 0 and i % 2 == 1):
                a, b = b, a
            pairs.append((a, b))
        rounds.append(pairs)
        rotating = rotating[-1:] + rotating[:-1]
    return rounds


def round_robin(teams, double=False, first_round=1):
    """Every pair of ``teams`` meets once (twice with ``double``, venues swapped).

    Match ids are ``"R<round>-<k>"`` with ``k`` counting from 1 within the round.
    """
    teams = list(teams)
    if len(teams) < 2:
        raise LeagueError("a round robin needs at least two teams")
    if len(set(teams)) != len(teams):
        raise LeagueError("duplicate team in round robin")
    rounds = _pairings(teams)
    legs = [rounds]
    if double:
        legs.append([[(a, h) for h, a in pairs] for pairs in rounds])
    matches = []
    number = first_round
    for leg in legs:
        for pairs in leg:
            for k, (home, away) in enumerate(pairs, start=1):
                matches.append(Match(f"R{number}-{k}", number, home, away))
            number += 1
    return matches
