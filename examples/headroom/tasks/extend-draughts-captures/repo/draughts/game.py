"""A game: the position, whose turn it is, the move history and the result."""

from __future__ import annotations

from .board import WHITE, Board, opponent, parse_fen, to_fen
from .errors import GameOverError, IllegalMoveError, NotationError
from .moves import Move, apply_move, legal_moves


def parse_move_text(text: str) -> tuple:
    """``"11-15"`` -> ``(11, 15)``. Whitespace around the text is ignored."""
    if not isinstance(text, str):
        raise NotationError("a move must be a string")
    parts = text.strip().split("-")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        raise NotationError(f"bad move {text!r}")
    squares = tuple(int(p) for p in parts)
    if not all(1 <= s <= 32 for s in squares):
        raise NotationError(f"bad square in move {text!r}")
    return squares


class Game:
    """A game from a starting position (the initial one by default).

    ``result`` is ``None`` while the game is on, otherwise ``"white"`` or ``"black"``
    (the winner). A player whose turn it is and who has no legal move (including having no
    pieces left) loses.
    """

    def __init__(self, board: Board = None, turn: str = WHITE):
        self.board = Board.initial() if board is None else board.copy()
        self.turn = turn
        self.history: list[Move] = []
        self._undo: list[tuple] = []
        self.result = None
        self._update_result()

    @classmethod
    def from_fen(cls, text: str) -> "Game":
        board, turn = parse_fen(text)
        return cls(board, turn)

    def fen(self) -> str:
        return to_fen(self.board, self.turn)

    def legal_moves(self) -> list:
        """Legal moves for the side to move, sorted by path; empty once the game is over."""
        if self.result is not None:
            return []
        return legal_moves(self.board, self.turn)

    def find_move(self, text: str) -> Move:
        """The legal move written as ``text`` (``"a-b"``), or ``IllegalMoveError``."""
        start, end = parse_move_text(text)
        for move in legal_moves(self.board, self.turn):
            if move.start == start and move.end == end:
                return move
        raise IllegalMoveError(f"{text} is not legal here")

    def play(self, move) -> Move:
        """Play a ``Move`` or move text; return the move played."""
        if self.result is not None:
            raise GameOverError("the game is over")
        if isinstance(move, str):
            move = self.find_move(move)
        elif move not in legal_moves(self.board, self.turn):
            raise IllegalMoveError(f"{move} is not legal here")
        self._undo.append((self.board, self.turn, self.result))
        self.board = apply_move(self.board, move)
        self.turn = opponent(self.turn)
        self.history.append(move)
        self._update_result()
        return move

    def undo(self) -> Move:
        """Take back the last move and return it; ``IllegalMoveError`` if there is none."""
        if not self.history:
            raise IllegalMoveError("nothing to undo")
        self.board, self.turn, self.result = self._undo.pop()
        return self.history.pop()

    def _update_result(self) -> None:
        if not legal_moves(self.board, self.turn):
            self.result = opponent(self.turn)
