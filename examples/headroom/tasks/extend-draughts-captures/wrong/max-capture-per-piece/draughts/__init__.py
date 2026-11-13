"""draughts: an 8x8 draughts engine."""

from .board import BLACK, WHITE, Board, Piece, opponent, parse_fen, to_fen
from .errors import (AmbiguousMoveError, DraughtsError, GameOverError, IllegalMoveError,
                     NotationError)
from .game import Game
from .geometry import from_rc, neighbour, ray, to_rc
from .moves import Move, apply_move, legal_moves
from .notation import format_game, parse_game

__all__ = [
    "BLACK", "WHITE", "Board", "Piece", "opponent", "parse_fen", "to_fen",
    "AmbiguousMoveError", "DraughtsError", "GameOverError", "IllegalMoveError",
    "NotationError", "Game", "from_rc", "neighbour", "ray", "to_rc", "Move", "apply_move",
    "legal_moves", "format_game", "parse_game",
]
