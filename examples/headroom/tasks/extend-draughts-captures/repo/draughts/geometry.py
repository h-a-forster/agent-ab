"""Board geometry: the 32 dark squares of an 8x8 board, numbered 1 to 32.

Rows are numbered 0 (top, Black's back row) to 7 (bottom, White's back row) and columns 0
(left) to 7 (right). Each row has four dark squares, numbered left to right: row 0 holds
squares 1-4 at columns 1, 3, 5, 7; row 1 holds 5-8 at columns 0, 2, 4, 6; and so on,
alternating. So square ``n`` is in row ``(n - 1) // 4``.

::

       c0  c1  c2  c3  c4  c5  c6  c7
    r0      1       2       3       4
    r1  5       6       7       8
    r2      9      10      11      12
    r3 13      14      15      16
    r4     17      18      19      20
    r5 21      22      23      24
    r6     25      26      27      28
    r7 29      30      31      32
"""

from __future__ import annotations

SIZE = 8
SQUARES = tuple(range(1, 33))

UP_LEFT, UP_RIGHT, DOWN_LEFT, DOWN_RIGHT = (-1, -1), (-1, 1), (1, -1), (1, 1)
DIRECTIONS = (UP_LEFT, UP_RIGHT, DOWN_LEFT, DOWN_RIGHT)


def check_square(square) -> int:
    if isinstance(square, bool) or not isinstance(square, int) or not 1 <= square <= 32:
        raise ValueError(f"not a square number: {square!r}")
    return square


def to_rc(square: int) -> tuple:
    """``(row, col)`` of a square number."""
    check_square(square)
    row, k = divmod(square - 1, 4)
    col = 2 * k + 1 if row % 2 == 0 else 2 * k
    return row, col


def from_rc(row: int, col: int):
    """The square number at ``(row, col)``, or ``None`` off the board or on a light square."""
    if not (0 <= row < SIZE and 0 <= col < SIZE) or (row + col) % 2 == 0:
        return None
    return row * 4 + col // 2 + 1


def neighbour(square: int, direction: tuple):
    """The diagonal neighbour in ``direction``, or ``None`` at the edge."""
    row, col = to_rc(square)
    return from_rc(row + direction[0], col + direction[1])


def ray(square: int, direction: tuple) -> list:
    """All squares from ``square`` (exclusive) to the edge in ``direction``, nearest first."""
    out = []
    nxt = neighbour(square, direction)
    while nxt is not None:
        out.append(nxt)
        nxt = neighbour(nxt, direction)
    return out


def row_of(square: int) -> int:
    return to_rc(square)[0]
