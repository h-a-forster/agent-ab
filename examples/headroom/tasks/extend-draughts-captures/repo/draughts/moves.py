"""Moves: generation and application. Only simple (non-capturing) moves so far."""

from __future__ import annotations

from dataclasses import dataclass

from .board import BLACK, WHITE, Board, Piece
from .errors import IllegalMoveError
from .geometry import DOWN_LEFT, DOWN_RIGHT, DIRECTIONS, UP_LEFT, UP_RIGHT, neighbour, row_of

FORWARD = {WHITE: (UP_LEFT, UP_RIGHT), BLACK: (DOWN_LEFT, DOWN_RIGHT)}
PROMOTION_ROW = {WHITE: 0, BLACK: 7}


@dataclass(frozen=True)
class Move:
    """A move: ``path`` is the start square followed by every square the piece lands on;
    ``captures`` the squares of the pieces it captures (empty for a simple move)."""

    path: tuple
    captures: tuple = ()

    @property
    def start(self) -> int:
        return self.path[0]

    @property
    def end(self) -> int:
        return self.path[-1]

    @property
    def is_capture(self) -> bool:
        return bool(self.captures)

    def __str__(self) -> str:
        return f"{self.path[0]}-{self.path[-1]}"


def piece_moves(board: Board, square: int) -> list:
    """Simple moves of the piece on ``square``: one step diagonally onto an empty square,
    forward only for men, any direction for kings."""
    piece = board.get(square)
    if piece is None:
        return []
    directions = DIRECTIONS if piece.king else FORWARD[piece.color]
    out = []
    for d in directions:
        target = neighbour(square, d)
        if target is not None and board.is_empty(target):
            out.append(Move((square, target)))
    return out


def legal_moves(board: Board, color: str) -> list:
    """All legal moves for ``color``, sorted by ``path``."""
    out = []
    for sq in board.squares(color):
        out.extend(piece_moves(board, sq))
    return sorted(out, key=lambda m: m.path)


def apply_move(board: Board, move: Move) -> Board:
    """A new board with ``move`` played. A man that ends on the far row becomes a king."""
    piece = board.get(move.start)
    if piece is None:
        raise IllegalMoveError(f"no piece on {move.start}")
    new = board.copy()
    new.remove(move.start)
    for sq in move.captures:
        new.remove(sq)
    king = piece.king or row_of(move.end) == PROMOTION_ROW[piece.color]
    new.put(move.end, Piece(piece.color, king))
    return new
