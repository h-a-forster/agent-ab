# swiss

Swiss-system chess tournaments: pairings, byes, results and tiebreak standings.
This file is the specification; the code must behave exactly as described here.

Scores and tiebreaks are `float`s (always multiples of 0.25, so exact). All errors are
`TournamentError`; `PairingError` (a subclass) means no valid pairing exists.

## Results

`RESULTS` maps a result code (white first) to `(white points, black points, played)`:
`"1-0"`, `"0-1"`, `"1/2-1/2"` are games played over the board; `"+/-"` (white wins by
forfeit), `"-/+"` (black wins by forfeit) and `"-/-"` (both forfeit, 0 points each) are
**unplayed**. A bye scores `bye_points` (0, 0.5 or 1; default 1) and is unplayed too.

## Tournament

```python
t = Tournament(bye_points=1.0)
t.add_player(pid, rating=0)    # only before round 1; pid a non-empty unique str, rating an int >= 0
t.withdraw(pid)                # not paired in later rounds; past games still count
rnd = t.pair_next_round()      # Round(number, boards, bye)
t.record(round_no, white_pid, result_code)   # recording again replaces the result
```

- `pair_next_round` raises `TournamentError` if the previous round still has a board without
  a result, or fewer than two players are active. `Round.boards` is a tuple of
  `(white_pid, black_pid)`; `Round.bye` is a pid or `None`.
- `t.games(pid)`: `(round, opponent, colour, points, played)` for each of the player's boards
  that has a result, in round order (`colour` is `"W"` or `"B"`).
- `t.score(pid)`: points from all results (played and forfeits) plus `bye_points` per bye.
- `t.entrant(pid)`: the player's pairing state as an `Entrant` (below): current score, rating,
  colour string over all paired rounds so far, the set of opponents met **over the board**,
  and `byes`, the number of byes the player has received in all earlier rounds.

## Pairing a round

`pair(entrants, round_no)` (used by `pair_next_round` with the active players) returns
`(boards, bye)`. `Entrant(pid, score=0.0, rating=0, colours="", opponents=frozenset(), byes=0)`;
`colours` has one character per earlier round: `W`, `B`, or `-` for a round without a colour
(bye, or not paired).

1. **Pairing order** (`pairing_order(entrants)`): score descending, then rating descending,
   then pid ascending.
2. **Bye** (`choose_bye(ordered)`): with an odd number of entrants, the bye goes to the
   **last** entrant in pairing order with `byes == 0`; if every entrant has had a bye, to the
   last entrant. The bye entrant is removed before matching.
3. **Matching**: take the first unmatched entrant in pairing order and try opponents in
   pairing order, skipping anyone it has already met over the board (`opponents`; a forfeited
   game is not a meeting). Choose the first opponent for which the remaining entrants can
   still all be matched (depth-first search with backtracking). If no complete matching
   exists, raise `PairingError`. Boards are listed in the order their pairs were formed.
4. **Colours** (`allocate_colours(higher, lower, round_no)` returns `(white, black)` entrants;
   `higher` is the one earlier in pairing order). The colour difference is
   `colours.count("W") - colours.count("B")`; `last_colour(e)` is the **most recent** `W` or
   `B` in `colours` (skipping `-`), or `None`.
   - If the colour differences differ, the entrant with the smaller difference gets white.
   - Otherwise, if both have a last colour and they differ, the entrant whose last colour was
     `B` gets white.
   - Otherwise the higher entrant gets white in odd rounds and black in even rounds.

## Tiebreaks

Only games played over the board count for tiebreaks; byes and forfeits (won, lost or
double) contribute nothing. "Opponent score" is the opponent's current `t.score`.
`t.tiebreaks(pid)` returns a dict:

- `"buchholz"`: the sum of the opponent scores of all played games.
- `"buchholz_cut1"`: the Buchholz minus the single lowest opponent score (exactly one value is
  removed, even when several opponents share the lowest score); 0 with no played games.
- `"sonneborn_berger"`: the sum of the scores of opponents beaten plus half the scores of
  opponents drawn with, over played games.
- `"wins"`: the number of played games won (an int).

## Standings

`t.standings()` returns `Standing(rank, pid, score, buchholz_cut1, buchholz,
sonneborn_berger, wins, rating)` for every player (withdrawn players included), ordered by
score, Buchholz Cut-1, Buchholz, Sonneborn-Berger, wins and rating, all descending, then by
pid ascending. `rank` is the 1-based position in that list.

## Tests

`python -m unittest discover -s tests -t .`
