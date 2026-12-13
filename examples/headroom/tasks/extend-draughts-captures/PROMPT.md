The `draughts` engine (read its README and the square diagram in `geometry.py`) only knows
simple moves. Add captures, flying kings, the capture rules below, draws and capture
notation. This touches `moves.py`, `game.py`, `notation.py`, `errors.py` and `__init__.py`
(which must also export `AmbiguousMoveError`). The README's invariants and everything not
changed below stay as they are, and the existing tests must keep passing.

## Movement

1. **Flying kings.** A king's simple move now goes any number of squares along one diagonal,
   over empty squares only, and may stop on any of them. Men move as before.

## Captures

2. **Men** capture by jumping over a diagonally adjacent opponent piece (man or king),
   forwards or backwards, onto the empty square directly beyond it.
3. **Kings** capture along a diagonal: every square between the king and an opponent piece
   must be empty, and the king lands on any empty square beyond that piece, as long as every
   square between the captured piece and the landing square is empty as well.
4. **Sequences.** After each jump the same piece must keep capturing if it can, from its
   landing square and in any direction (including back the way it came). A move is a
   complete sequence: it ends only when no further capture is possible. Every different
   complete sequence is a separate legal move (for a king, different landing squares give
   different moves).
5. **Captured pieces stay until the move ends.** During a sequence the captured pieces remain
   on the board: they cannot be captured a second time and they block (a piece cannot jump
   over, land on or pass through their squares). They are all removed when the move is
   complete. The moving piece's starting square counts as empty during its own sequence.
6. **Capture is mandatory.** If the side to move has any capture, only captures are legal.
7. **Maximum capture.** Only the sequences that capture the largest number of pieces are
   legal; kings and men count one each. All sequences that tie for the maximum are legal.
8. **Promotion.** A man becomes a king only if its move ends on the far row (row 0 for
   White, row 7 for Black). A man that reaches the far row in the middle of a capture and can
   capture further (by the rules for men) must continue, and does not become a king unless
   its move ends on the far row. Throughout a man's sequence only rule 2 applies, never the
   king rules.
9. **Representation.** A capture's `Move.path` is the start square followed by every landing
   square in order, and `captures` the squares of the captured pieces in the order they were
   jumped. `legal_moves` still returns moves sorted by `path`. `apply_move` removes the
   captured pieces and promotes as in rule 8.

## Notation

10. `str(move)` of a capture is its full path joined by `x` with no spaces (`"9x18x27"`);
    simple moves stay `"a-b"`.
11. `Game.find_move(text)` and `Game.play(text)` accept, after stripping surrounding
    whitespace, either `a-b` or two or more squares joined by lowercase `x`; squares are
    decimal numbers 1-32. Anything else (spaces inside, mixed or other separators, empty
    parts, out-of-range squares) raises `NotationError`.
    - `a-b` means the legal simple move from `a` to `b`; when a capture is available it is
      therefore illegal (`IllegalMoveError`).
    - `x` text first matches the legal capture whose path is exactly those squares. If there
      is none and exactly two squares were given, it is shorthand for start and end: the one
      legal capture with that start and end square; if several legal captures match, raise
      `AmbiguousMoveError` (a new subclass of `IllegalMoveError`). Otherwise
      `IllegalMoveError`.
12. `format_game` writes each move with `str(move)`, so records with captures replay through
    `parse_game`.

## Game end and draws

13. `Game.result` is `None`, `"white"`, `"black"` or now also `"draw"`, and the new
    `Game.draw_reason` is `"repetition"` or `"kings"` for a draw and `None` otherwise. After every move, first: if
    the side to move has no legal move, the other side wins (as before). Otherwise the game
    is drawn
    - by **repetition** when the position (the placement of all pieces and the side to move)
      has now occurred for the third time in the game, counting the game's starting position;
    - by **king moves** when the last 20 moves of the game (by either side, counting only
      moves played in this `Game`) were all non-capturing moves by kings.
    If both apply, the reason is `"repetition"`.
14. `undo()` restores the exact earlier state, including `result`, `draw_reason` and
    whatever the draw rules need to keep counting correctly afterwards.
