"""Exceptions raised by the swiss package."""


class TournamentError(Exception):
    """An operation that the tournament's current state does not allow, or bad input."""


class PairingError(TournamentError):
    """No complete pairing satisfies the rules."""
