"""Pieces and the board, plus the FEN-style position text."""

from __future__ import annotations

from typing import NamedTuple

from .errors import NotationError
from .geometry import SQUARES, check_square

WHITE = "white"
BLACK = "black"


def opponent(color: str) -> str:
    return BLACK if color == WHITE else WHITE


class Piece(NamedTuple):
    color: str
    king: bool = False

    @property
    def symbol(self) -> str:
        s = "w" if self.color == WHITE else "b"
        return s.upper() if self.king else s


class Board:
    """Which piece stands on which of the 32 squares. Mutable; use ``copy()``."""

    def __init__(self, pieces=None):
        self._sq: dict[int, Piece] = {}
        for square, piece in (pieces or {}).items():
            self.put(square, piece)

    @classmethod
    def initial(cls) -> "Board":
        """Black men on 1-12, White men on 21-32."""
        board = cls()
        for sq in range(1, 13):
            board.put(sq, Piece(BLACK))
        for sq in range(21, 33):
            board.put(sq, Piece(WHITE))
        return board

    def get(self, square: int):
        """The piece on ``square`` or ``None``."""
        return self._sq.get(check_square(square))

    def is_empty(self, square: int) -> bool:
        return self.get(square) is None

    def put(self, square: int, piece: Piece) -> None:
        check_square(square)
        if not isinstance(piece, Piece) or piece.color not in (WHITE, BLACK):
            raise ValueError(f"not a piece: {piece!r}")
        self._sq[square] = Piece(piece.color, bool(piece.king))

    def remove(self, square: int) -> Piece:
        check_square(square)
        return self._sq.pop(square)

    def squares(self, color: str) -> list:
        """Squares holding ``color``'s pieces, ascending."""
        return sorted(sq for sq, p in self._sq.items() if p.color == color)

    def copy(self) -> "Board":
        b = Board()
        b._sq = dict(self._sq)
        return b

    def key(self) -> frozenset:
        """A hashable snapshot of the placement."""
        return frozenset(self._sq.items())

    def __eq__(self, other) -> bool:
        if not isinstance(other, Board):
            return NotImplemented
        return self._sq == other._sq

    __hash__ = None

    def __str__(self) -> str:
        rows = []
        for row in range(8):
            cells = []
            for col in range(8):
                if (row + col) % 2 == 0:
                    cells.append(" ")
                else:
                    sq = row * 4 + col // 2 + 1
                    p = self._sq.get(sq)
                    cells.append(p.symbol if p else ".")
            rows.append("".join(cells))
        return "\n".join(rows)


def to_fen(board: Board, turn: str) -> str:
    """``"W:W21,22,K30:B1,2"``: side to move, then White's and Black's squares ascending;
    ``K`` marks kings."""
    def side(color):
        return ",".join(("K" if board.get(sq).king else "") + str(sq)
                        for sq in board.squares(color))
    return f"{'W' if turn == WHITE else 'B'}:W{side(WHITE)}:B{side(BLACK)}"


def parse_fen(text: str) -> tuple:
    """Parse ``to_fen`` output (whitespace around parts is ignored) into ``(board, turn)``.

    Each side's list may be empty, square numbers must be 1-32, and a square may appear only
    once in the whole text; otherwise ``NotationError``.
    """
    if not isinstance(text, str):
        raise NotationError("FEN must be a string")
    parts = [p.strip() for p in text.strip().split(":")]
    if len(parts) != 3 or parts[0] not in ("W", "B"):
        raise NotationError(f"bad FEN {text!r}")
    turn = WHITE if parts[0] == "W" else BLACK
    board = Board()
    seen = set()
    for part, color in zip(parts[1:], (WHITE, BLACK)):
        tag = "W" if color == WHITE else "B"
        if not part.startswith(tag):
            raise NotationError(f"bad FEN {text!r}: expected {tag}")
        body = part[1:].strip()
        if not body:
            continue
        for item in body.split(","):
            item = item.strip()
            king = item.startswith("K")
            digits = item[1:] if king else item
            if not digits.isdigit() or not 1 <= int(digits) <= 32:
                raise NotationError(f"bad square {item!r} in FEN")
            sq = int(digits)
            if sq in seen:
                raise NotationError(f"square {sq} listed twice in FEN")
            seen.add(sq)
            board.put(sq, Piece(color, king))
    return board, turn


__all__ = ["WHITE", "BLACK", "opponent", "Piece", "Board", "to_fen", "parse_fen", "SQUARES"]
