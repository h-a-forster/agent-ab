`leaguetable` (read README.md) ranks teams only by points, goal difference, goals scored and
name. The competition's rules committee wants the real regulations: a head-to-head tiebreak
chain, awarded results (forfeits), point deductions, fair-play records, and a split of the
league into groups late in the season. Extend the library; the work touches `models.py`,
`table.py` (or a new module it uses), `render.py` and `league.py`. Everything in README.md
stays true except the ordering rule of `standings()`, which the rules below replace; existing
methods keep their signatures and behaviour.

**New `Row` fields**, present on every row: `away_goals` (int: goals the team scored in its
away matches, awarded results excluded), `fair_play` (int, see `book`), `deducted` (int: total
points deducted, 0 if none) and `group` (int: 1-based group number after `split`, `None`
before). `Row.points` is now the points earned minus `deducted`. Existing fields keep their
meaning; awarded results count in `played`, `won`/`lost`, `goals_for`, `goals_against` and
`form` like any other result.

**Awarded results**: `League.award(match_id, winner)`.
- `winner` is the match's home or away team: the match counts as a 3-0 win for `winner`
  (3 goals to the winner, 0 to its opponent, whichever side is at home).
- `winner=None` is a double forfeit: recorded as 0-0 but counted as a loss for both teams
  (each gets the league's `loss` points, `lost` goes up by one and form shows `L`; it is not a
  draw).
- An unknown match id raises `KeyError`; any other `winner` raises `LeagueError`.
- `award` replaces any existing result of the match (no overwrite flag needed). `record` and
  `record_score` on a match with an awarded result follow the existing rule (`LeagueError`
  unless `overwrite=True`, which replaces the award with the played result). `clear` removes
  an awarded result like any other.
- `Result` gains a field `awarded: bool = False` (so `Result(2, 1)` still works and played
  results have `awarded == False`). `result(match_id)` of an awarded match returns a `Result`
  with the awarded goals (`3, 0`, `0, 3` or `0, 0`) and `awarded == True`.
- Goals of awarded results count toward goals scored, goals conceded and goal difference
  (overall and head-to-head) but never toward away goals (overall or head-to-head).

**Point deductions**: `League.deduct(team, points)`. `points` must be an int >= 1 (otherwise
`ValueError`; bools are rejected the same way); an unknown team raises `KeyError`. Deductions
accumulate and may make a team's points negative. They affect overall points only:
head-to-head mini-tables (below) use the points earned in the matches, ignoring deductions.

**Fair play**: `League.book(team, yellow=0, red=0)` adds cards to the team's record, and
`Row.fair_play` is total yellow cards + 3 x total red cards. Counts must be ints >= 0
(otherwise `ValueError`; bools rejected); an unknown team raises `KeyError`. Fewer fair-play
points rank higher.

**Ordering of `standings()`** (positions are still 1..n with none shared):
1. Points (after deductions), descending. Teams level on points form a tied set.
2. A tied set of two or more teams is ordered by a head-to-head mini-table built from the
   results of every match in which both teams belong to that set (any round, awarded results
   included, unplayed matches ignored). Criteria, in order, all computed within the
   mini-table and all "higher is better": (a) points earned with the league's win/draw/loss
   values (no deductions), (b) goal difference, (c) goals scored, (d) away goals scored.
3. If those criteria split the set into smaller subsets, each subset that still holds two or
   more teams level on all four criteria is ordered by applying step 2 again to that subset
   alone (a fresh mini-table counting only matches among the subset's teams), recursively.
4. When step 2 separates none of the teams of a set (all level on all four mini-table
   criteria, for example because they have not played each other), that set is ordered by
   the overall criteria: goal difference (descending), goals scored (descending), away goals
   scored (descending), fair-play points (ascending), then team name (ascending, plain `str`
   comparison). Overall criteria are used only in this case, never while step 2 still
   separates some teams of the set.

**Split**: `League.split(sizes)`.
- `sizes` is a list or tuple of at least two ints >= 1 summing to the number of teams
  (otherwise `ValueError`). Calling `split` a second time raises `LeagueError`.
- Groups are fixed from `standings()` at the moment of the call: group 1 is the first
  `sizes[0]` teams, group 2 the next `sizes[1]`, and so on. Membership never changes
  afterwards, whatever results, awards, deductions or bookings follow (including changes to
  results of matches played before the split).
- After the split, `standings()` lists group 1's teams first, then group 2's, and so on, with
  positions running 1..n across the groups. Within a group, teams are ordered by the rules
  above applied to that group's teams only: a tied set never contains teams of another group
  (mini-tables still count matches from the whole season). Each row's `group` is its group
  number.

**`table_text()`** keeps its layout, plus:
- A team with `deducted > 0` gets `*` appended to its points cell, which stays right-aligned
  in the same 4-character column (e.g. ` 10*`, ` -2*`).
- After a split, a line of `-` characters exactly as long as the header line separates
  consecutive groups.
- After the last team row, one line per team with deductions, in table order:
  `* <team>: <n> point deducted` when n is 1, otherwise `* <team>: <n> points deducted`.

As before, every failed call leaves the league unchanged.
