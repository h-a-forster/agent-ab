"""Moves: generation and application, including captures."""

from __future__ import annotations

from dataclasses import dataclass

from .board import BLACK, WHITE, Board, Piece
from .errors import IllegalMoveError
from .geometry import DOWN_LEFT, DOWN_RIGHT, DIRECTIONS, UP_LEFT, UP_RIGHT, neighbour, ray, row_of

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
        if self.captures:
            return "x".join(str(sq) for sq in self.path)
        return f"{self.path[0]}-{self.path[-1]}"


def piece_moves(board: Board, square: int) -> list:
    """Simple moves of the piece on ``square``: men one step diagonally forward, kings any
    number of empty squares along a diagonal."""
    piece = board.get(square)
    if piece is None:
        return []
    out = []
    if piece.king:
        for d in DIRECTIONS:
            for target in ray(square, d):
                if not board.is_empty(target):
                    break
                out.append(Move((square, target)))
        return out
    for d in FORWARD[piece.color]:
        target = neighbour(square, d)
        if target is not None and board.is_empty(target):
            out.append(Move((square, target)))
    return out


def piece_captures(board: Board, square: int) -> list:
    """Every complete capture sequence of the piece on ``square``."""
    piece = board.get(square)
    if piece is None:
        return []
    work = board.copy()
    work.remove(square)  # the start square counts as empty during the sequence
    out: list = []
    _extend(work, piece, square, (square,), (), out)
    return out


def _jumps(board: Board, piece: Piece, square: int, captured: tuple):
    """``(victim, landing)`` pairs for one jump from ``square``."""
    for d in DIRECTIONS:
        if piece.king:
            line = ray(square, d)
            i = 0
            while i < len(line) and board.is_empty(line[i]):
                i += 1
            if i == len(line):
                continue
            victim = line[i]
            if board.get(victim).color == piece.color or victim in captured:
                continue
            for land in line[i + 1:]:
                if not board.is_empty(land):
                    break
                yield victim, land
        else:
            victim = neighbour(square, d)
            if victim is None:
                continue
            land = neighbour(victim, d)
            target = board.get(victim)
            if land is None or target is None or target.color == piece.color \
                    or victim in captured or not board.is_empty(land):
                continue
            yield victim, land


def _extend(board, piece, square, path, captured, out) -> None:
    found = False
    for victim, land in _jumps(board, piece, square, captured):
        found = True
        nxt = piece
        if not piece.king and row_of(land) == PROMOTION_ROW[piece.color]:
            nxt = Piece(piece.color, True)
        _extend(board, nxt, land, path + (land,), captured + (victim,), out)
    if not found and captured:
        out.append(Move(path, captured))


def legal_moves(board: Board, color: str) -> list:
    """All legal moves for ``color``, sorted by ``path``: the longest capture sequences if
    there is any capture, otherwise the simple moves."""
    captures = []
    for sq in board.squares(color):
        captures.extend(piece_captures(board, sq))
    if captures:
        most = max(len(m.captures) for m in captures)
        return sorted((m for m in captures if len(m.captures) == most), key=lambda m: m.path)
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
