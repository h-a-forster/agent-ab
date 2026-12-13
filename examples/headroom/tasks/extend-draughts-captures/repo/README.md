# draughts

An 8x8 draughts engine: board and positions, move generation, games and game records.
So far it only knows simple moves; captures are not implemented yet.

```python
from draughts import Game, format_game

g = Game()                 # Black men on 1-12, White men on 21-32, White to move
g.play("22-18")
g.play("11-15")
g.fen()                    # 'W:W18,21,23,...:B1,2,...'
format_game(g)             # '1. 22-18 11-15'
```

## Modules

* `geometry.py`  square numbering (1-32, see the diagram in the module docstring),
  `to_rc` / `from_rc`, `neighbour`, `ray`, the four `DIRECTIONS`
* `board.py`     `Piece(color, king)`, `Board`, `WHITE` / `BLACK`, `to_fen` / `parse_fen`
* `moves.py`     `Move(path, captures)`, `legal_moves(board, color)`, `apply_move`
* `game.py`      `Game`: `play`, `undo`, `legal_moves`, `find_move`, `result`
* `notation.py`  `format_game`, `parse_game`
* `errors.py`    `DraughtsError`; `NotationError` (also a `ValueError`),
  `IllegalMoveError`, `GameOverError`

## Rules implemented

* White moves first and moves up the board (towards row 0); Black moves down.
* A man moves one square diagonally forward onto an empty square. A king moves one square
  diagonally in any direction.
* A man whose move ends on the far row (row 0 for White, row 7 for Black) becomes a king.
* The player to move who has no legal move (or no pieces) loses.

## Invariants

1. `legal_moves` returns moves sorted by `path` (tuple order), and `Game.legal_moves()` is
   empty once `result` is set.
2. `Move.path` is the start square followed by every landing square; `captures` holds the
   squares of captured pieces. `str(move)` is the move's text.
3. `Game.play` accepts only a move in `legal_moves()` (as a `Move` or as text) and raises
   `IllegalMoveError` otherwise, leaving the game unchanged; after the game is over it
   raises `GameOverError`.
4. `Game.undo()` restores exactly the state before the last `play` (board, turn, result,
   history), however many times it is called, back to the start.
5. Boards from `apply_move` are new objects; the input board is never modified.
6. `format_game` output replays through `parse_game` to the same position.

Run the tests with `python -m unittest discover -s tests -t .`.
