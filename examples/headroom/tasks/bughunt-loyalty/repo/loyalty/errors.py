"""Exceptions raised by the loyalty package."""


class LoyaltyError(ValueError):
    """Invalid request: bad arguments, unknown references, dates out of order."""


class InsufficientPoints(LoyaltyError):
    """A redemption asked for more points than are usable on its date."""
