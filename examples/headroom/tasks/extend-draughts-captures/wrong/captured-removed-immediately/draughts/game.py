"""A game: the position, whose turn it is, the move history and the result."""

from __future__ import annotations

import re

from .board import WHITE, Board, opponent, parse_fen, to_fen
from .errors import AmbiguousMoveError, GameOverError, IllegalMoveError, NotationError
from .moves import Move, apply_move, legal_moves

_SIMPLE = re.compile(r"^(\d+)-(\d+)$")
_CAPTURE = re.compile(r"^\d+(?:x\d+)+$")
KING_MOVE_LIMIT = 20


def parse_move_text(text: str) -> tuple:
    """``"11-15"`` -> ``("-", (11, 15))``; ``"9x18x27"`` -> ``("x", (9, 18, 27))``."""
    if not isinstance(text, str):
        raise NotationError("a move must be a string")
    stripped = text.strip()
    if _SIMPLE.match(stripped):
        kind, parts = "-", stripped.split("-")
    elif _CAPTURE.match(stripped):
        kind, parts = "x", stripped.split("x")
    else:
        raise NotationError(f"bad move {text!r}")
    if not all(p.isascii() for p in parts):
        raise NotationError(f"bad move {text!r}")
    squares = tuple(int(p) for p in parts)
    if not all(1 <= s <= 32 for s in squares):
        raise NotationError(f"bad square in move {text!r}")
    return kind, squares


class Game:
    """A game from a starting position (the initial one by default).

    ``result`` is ``None`` while the game is on, otherwise ``"white"`` or ``"black"`` (the
    winner) or ``"draw"`` (``draw_reason`` says why). A player whose turn it is and who has
    no legal move (including having no pieces left) loses.
    """

    def __init__(self, board: Board = None, turn: str = WHITE):
        self.board = Board.initial() if board is None else board.copy()
        self.turn = turn
        self.history: list[Move] = []
        self._undo: list[tuple] = []
        self._positions = [self._key()]
        self._king_plies: list[bool] = []
        self.result = None
        self.draw_reason = None
        self._update_result()

    @classmethod
    def from_fen(cls, text: str) -> "Game":
        board, turn = parse_fen(text)
        return cls(board, turn)

    def fen(self) -> str:
        return to_fen(self.board, self.turn)

    def _key(self) -> tuple:
        return self.board.key(), self.turn

    def legal_moves(self) -> list:
        """Legal moves for the side to move, sorted by path; empty once the game is over."""
        if self.result is not None:
            return []
        return legal_moves(self.board, self.turn)

    def find_move(self, text: str) -> Move:
        """The legal move written as ``text`` (see the README), or ``IllegalMoveError``."""
        kind, squares = parse_move_text(text)
        moves = legal_moves(self.board, self.turn)
        if kind == "-":
            for move in moves:
                if not move.is_capture and move.path == squares:
                    return move
            raise IllegalMoveError(f"{text} is not legal here")
        for move in moves:
            if move.is_capture and move.path == squares:
                return move
        if len(squares) == 2:
            matches = [m for m in moves if m.is_capture and m.start == squares[0]
                       and m.end == squares[1]]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise AmbiguousMoveError(f"{text} matches {', '.join(map(str, matches))}")
        raise IllegalMoveError(f"{text} is not legal here")

    def play(self, move) -> Move:
        """Play a ``Move`` or move text; return the move played."""
        if self.result is not None:
            raise GameOverError("the game is over")
        if isinstance(move, str):
            move = self.find_move(move)
        elif move not in legal_moves(self.board, self.turn):
            raise IllegalMoveError(f"{move} is not legal here")
        king_ply = self.board.get(move.start).king and not move.is_capture
        self._undo.append((self.board, self.turn, self.result, self.draw_reason))
        self.board = apply_move(self.board, move)
        self.turn = opponent(self.turn)
        self.history.append(move)
        self._positions.append(self._key())
        self._king_plies.append(king_ply)
        self._update_result()
        return move

    def undo(self) -> Move:
        """Take back the last move and return it; ``IllegalMoveError`` if there is none."""
        if not self.history:
            raise IllegalMoveError("nothing to undo")
        self.board, self.turn, self.result, self.draw_reason = self._undo.pop()
        self._positions.pop()
        self._king_plies.pop()
        return self.history.pop()

    def _update_result(self) -> None:
        if not legal_moves(self.board, self.turn):
            self.result = opponent(self.turn)
            return
        if self._positions.count(self._positions[-1]) >= 3:
            self.result, self.draw_reason = "draw", "repetition"
        elif len(self._king_plies) >= KING_MOVE_LIMIT \
                and all(self._king_plies[-KING_MOVE_LIMIT:]):
            self.result, self.draw_reason = "draw", "kings"
