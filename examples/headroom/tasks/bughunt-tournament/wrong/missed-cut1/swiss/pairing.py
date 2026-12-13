"""Pairing one Swiss round.

An ``Entrant`` is the state of one active player before the round. ``colours`` has one
character per earlier round: ``W`` (played or forfeited with white), ``B`` (black) or ``-``
(no colour: bye or not paired).
"""

from dataclasses import dataclass, field

from .errors import PairingError, TournamentError
from .ordering import order_players


@dataclass(frozen=True)
class Entrant:
    pid: str
    score: float = 0.0
    rating: int = 0
    colours: str = ""
    opponents: frozenset = field(default_factory=frozenset)
    byes: int = 0


def pairing_order(entrants):
    """Score descending, rating descending, pid ascending."""
    return order_players(entrants, lambda e: (e.score, e.rating), lambda e: e.pid)


def colour_difference(entrant):
    return entrant.colours.count("W") - entrant.colours.count("B")


def last_colour(entrant):
    """The most recent colour the entrant had (``"W"``/``"B"``), or None."""
    for colour in reversed(entrant.colours):
        if colour in "WB":
            return colour
    return None


def allocate_colours(higher, lower, round_no):
    """Return ``(white, black)`` for two entrants; ``higher`` comes first in pairing order."""
    dh, dl = colour_difference(higher), colour_difference(lower)
    if dh != dl:
        return (higher, lower) if dh < dl else (lower, higher)
    lh, ll = last_colour(higher), last_colour(lower)
    if lh is not None and ll is not None and lh != ll:
        return (higher, lower) if lh == "B" else (lower, higher)
    if round_no % 2 == 1:
        return higher, lower
    return lower, higher


def choose_bye(ordered):
    """The bye for an odd field: the lowest entrant in pairing order without an earlier bye."""
    for entrant in reversed(ordered):
        if entrant.byes == 0:
            return entrant
    return ordered[-1]


def _match(players):
    if not players:
        return []
    first, rest = players[0], players[1:]
    for i, other in enumerate(rest):
        if other.pid in first.opponents or first.pid in other.opponents:
            continue
        tail = _match(rest[:i] + rest[i + 1:])
        if tail is not None:
            return [(first, other)] + tail
    return None


def pair(entrants, round_no):
    """Pair a round. Returns ``(boards, bye)``: ``boards`` is a list of ``(white_pid, black_pid)``
    and ``bye`` is a pid or None."""
    if isinstance(round_no, bool) or not isinstance(round_no, int) or round_no < 1:
        raise TournamentError("round_no must be an int >= 1")
    pids = [e.pid for e in entrants]
    if len(set(pids)) != len(pids):
        raise TournamentError("duplicate entrant")
    ordered = pairing_order(entrants)
    bye = None
    if len(ordered) % 2:
        bye = choose_bye(ordered)
        ordered = [e for e in ordered if e is not bye]
    matched = _match(ordered)
    if matched is None:
        raise PairingError(f"no valid pairing for round {round_no}")
    boards = []
    for higher, lower in matched:
        white, black = allocate_colours(higher, lower, round_no)
        boards.append((white.pid, black.pid))
    return boards, (bye.pid if bye else None)
