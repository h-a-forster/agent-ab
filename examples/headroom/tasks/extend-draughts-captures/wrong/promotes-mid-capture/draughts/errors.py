"""Exception types raised by the draughts engine."""


class DraughtsError(Exception):
    """Base class for every error the engine raises."""


class NotationError(DraughtsError, ValueError):
    """Text could not be parsed as a square, move, position or game record."""


class IllegalMoveError(DraughtsError):
    """The move is not one of the legal moves in the current position."""


class GameOverError(DraughtsError):
    """A move was played after the game had ended."""


class AmbiguousMoveError(IllegalMoveError):
    """Shorthand capture text matches more than one legal capture."""
