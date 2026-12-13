# leaguetable

Fixtures, results and the standings table of a sports league.

```python
from leaguetable import League

lg = League(["Ash", "Birch", "Cedar", "Dale"])
lg.schedule(double=True)                 # 6 rounds, ids "R1-1", "R1-2", ...
lg.record("R1-1", 2, 1)
lg.record_score("R1-2", "0 - 0")
for row in lg.standings():
    print(row.position, row.team, row.points, row.goal_difference, row.form)
print(lg.table_text())
```

* `models.py`    `Match`, `Result`, `Row` (one standings line; `goal_difference` is derived)
* `scores.py`    goal-count validation and `parse_score`
* `fixtures.py`  `round_robin(teams, double=False, first_round=1)` (circle method)
* `table.py`     `build_rows` (accumulate results into rows) and `rank` (order + positions)
* `render.py`    `render_table(rows)`: fixed-width text table
* `league.py`    `League`, the public entry point
* `errors.py`    `LeagueError` (a `ValueError`)

## Invariants

- Team names are distinct non-empty strings; a league has at least two teams. Every team has
  exactly one row in `standings()`, including teams that have not played.
- Only matches with a result count. A match has at most one result; `record` on a match that
  already has one raises `LeagueError` unless `overwrite=True`. Unknown match ids raise
  `KeyError`. Goal counts are non-negative ints (`TypeError` for non-ints and bools,
  `ValueError` for negatives).
- Points per match come from `League(..., win=3, draw=1, loss=0)`.
- `standings()` returns fresh `Row` objects ordered by points, then goal difference, then
  goals scored (all descending), then team name ascending; `position` is 1..n with no
  shared positions.
- `Row.form` holds the team's last five outcomes (`W`/`D`/`L`), oldest first, in
  chronological order: by round, then by scheduling order within a round.
- `table_text()` lines are right-stripped and each ends with `\n`.
- Every failed call leaves the league unchanged.

Run the tests with `python -m unittest discover -s tests -t .`.
