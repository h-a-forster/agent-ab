Implement `standings(text)` in `league.py` (a stub now): it parses a league results file and
returns the ranked table. Follow the specification exactly; everything in it is checked.
Standard library only.

## Interface

```python
class LeagueError(ValueError): ...

@dataclass(frozen=True)
class Row:
    team: str
    played: int
    won: int
    drawn: int
    lost: int
    gf: int        # goals for
    ga: int        # goals against
    gd: int        # gf - ga
    points: int

def standings(text: str) -> list[Row]: ...
```

Keep `LeagueError` and `Row` as defined in the stub.

## File format

Lines are separated by `\n` or `\r\n`. Each line is stripped of surrounding whitespace; empty
lines and lines starting with `#` are ignored. A line is split into tokens on runs of
whitespace. A **team name** is an ASCII letter followed by zero or more ASCII letters, digits or
underscores, and is not `deduct`. A **number** is one or more ASCII digits (`0`-`9`, leading
zeros allowed). A **score** is `<number>-<number>`.

The first non-ignored line must be the header `teams: <name> <name> ...` (the first token is
exactly `teams:`, at least one name, names unique; names are case-sensitive). It appears exactly
once. Every other line is one of:

- `<home> <score> <away>` - a match, `<home>` scoring the first number;
- `<home> <score> <away> p<number>-<number>` - a match decided by a penalty shootout; allowed only
  when the score is a draw, and the two shootout numbers must differ;
- `<home> W/O <away>` - a walkover: `<home>` wins without playing;
- `deduct <team> <number>` - a points deduction; the number must be at least 1.

Every other shape, an unknown team, a team playing itself, or a second match (of any kind) with
the same `<home>` and `<away>` in the same order raises `LeagueError` (the reverse fixture is a
different match). A file without the header, also an empty file, is a `LeagueError`.

## Points and statistics

- A win is 3 points and a loss 0.
- A draw without a shootout is 1 point each. A draw with a shootout gives the shootout winner 2
  points and the loser 1; in the statistics it is still a draw for both (`drawn`, not
  `won`/`lost`), and shootout goals are never goals.
- A walkover counts as a played match won 3-0 by `<home>` (win, 3 points, 3 goals for, 0
  against; for `<away>`: a loss, 0 goals for, 3 against) and `<away>` additionally loses 1
  point.
- Deductions subtract from `points` (several deductions add up). `points` may be negative.
- **Away goals** of a team (used only for ranking) are the goals it scored in matches where it
  was `<away>`; a walkover gives no away goals.

## Ranking

Every team in the header has a row, played or not. Rows are sorted by `points`, descending.
A set `S` of two or more teams level on `points` is ordered as follows:

1. Build a mini-table for `S` from the matches in which both teams belong to `S`, excluding
   walkovers. For each team: mini-points (3 / 1 / 0, with the 2 / 1 split for shootouts as
   above; deductions and walkover penalties do not apply), mini goal difference and mini goals
   scored.
2. Order `S` by (mini-points, mini goal difference, mini goals scored), all descending. Teams
   equal on all three form groups.
3. A group of one team is placed. A group of two or more teams that is smaller than `S` is
   ordered by applying this procedure, from step 1, to that group alone (so its mini-table
   counts only matches among the group's members). A group that is all of `S` (the mini-table
   separated no one) is ordered by the overall criteria: overall `gd`, then overall `gf`, then
   away goals, then `won`, all descending, then team name ascending (plain string comparison).
