"""Game records: numbered move lists such as ``"1. 22-18 11-15 2. 18-14"``."""

from __future__ import annotations

import re

from .board import BLACK, WHITE
from .errors import NotationError
from .game import Game

_NUMBER = re.compile(r"^(\d+)\.(\.\.)?$")


def format_game(game: Game, start_turn: str = WHITE) -> str:
    """The game's moves as a record. Each White move is preceded by its move number
    (``"1."``, ``"2."``, ...); if the game started with Black to move, the record starts with
    ``"1..."``. Tokens are separated by single spaces."""
    tokens = []
    number = 1
    turn = start_turn
    for i, move in enumerate(game.history):
        if turn == WHITE:
            tokens.append(f"{number}.")
        elif i == 0:
            tokens.append(f"{number}...")
        tokens.append(str(move))
        if turn == BLACK:
            number += 1
        turn = BLACK if turn == WHITE else WHITE
    return " ".join(tokens)


def parse_game(text: str, fen: str = None) -> Game:
    """Replay a record onto a new game (from ``fen`` if given) and return it.

    Move-number tokens (``"3."``, ``"3..."``) are skipped; every other whitespace-separated
    token is played with ``Game.play``. Errors from ``play`` propagate.
    """
    if not isinstance(text, str):
        raise NotationError("a game record must be a string")
    game = Game() if fen is None else Game.from_fen(fen)
    for token in text.split():
        if _NUMBER.match(token):
            continue
        game.play(token)
    return game
