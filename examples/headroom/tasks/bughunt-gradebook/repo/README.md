# gradebook

A course gradebook: weighted categories, drop-lowest-N, late penalties and letter grades.
This file is the specification; the code must behave exactly as described here.

All numbers are `decimal.Decimal`. Numeric inputs (weights, points, cutoffs, penalties) may be
`int`, `str` or `Decimal`; `float` and `bool` raise `InvalidValue`. Times are naive
`datetime` objects.

## Errors

`GradebookError` is the base class. `InvalidValue` (also a `ValueError`) for bad values or
types, `UnknownName` (also a `KeyError`) for a student, category or assignment that was never
added, `DuplicateName` (also a `ValueError`) when adding a name twice. A call that raises
changes nothing.

## Building a gradebook

```python
gb = Gradebook(scale=None)          # None means DEFAULT_SCALE
gb.add_category(name, weight, drop_lowest=0, late_penalty=10, max_late_days=5)
gb.add_assignment(name, category, points, due=None)
gb.add_student(student)
gb.record(student, assignment, points, submitted=None, excused=False)
gb.clear(student, assignment)       # remove a recorded score (UnknownName if none)
```

- `weight` > 0, `drop_lowest` and `max_late_days` are ints >= 0, `late_penalty` is a percent
  in [0, 100], an assignment's `points` (points possible) is > 0.
- `record` stores one score per (student, assignment); recording again replaces it. `points`
  must be >= 0 and may exceed the points possible (extra credit). With `excused=True`,
  `points` must be `None`. `submitted` is the hand-in time (`None` means on time).
- `gb.students`, `gb.categories`, `gb.assignments` and `gb.category_assignments(category)`
  list names in the order they were added.

## Lateness

`late_days(submitted, due)` (module function; `gb.late_days(student, assignment)` applies it to
a recorded score) is the number of **started** 24-hour periods after `due`:
`ceil((submitted - due) / 24 hours)`. It is 0 when `submitted` or `due` is `None` or
`submitted <= due`. So one second late is 1 day, exactly 24 hours late is 1 day, and 24 hours
plus one second is 2 days. `gb.late_days` is 0 for unrecorded and excused scores.

`gb.effective_points(student, assignment)` is the recorded points after the late penalty of
the assignment's category (not rounded):

- 0 late days: the recorded points unchanged.
- 1 to `max_late_days` late days: `max(0, points - days * late_penalty / 100 * points_possible)`.
- more than `max_late_days` late days: 0.

It is `None` for an unrecorded or excused score.

## Categories

For a student and a category, the **graded** assignments are the category's assignments with a
recorded, non-excused score. Unrecorded and excused assignments are ignored entirely: they do
not count as graded, as dropped, or towards `drop_lowest`.

- **Dropping.** `k = min(drop_lowest, number_of_graded - 1)` graded assignments are dropped
  (never all of them; none when there are fewer than two). The dropped ones are the `k` with the
  lowest **percentage** `effective_points / points_possible`; among equal percentages the
  assignment added earlier is dropped first. `gb.dropped(student, category)` returns the
  dropped names in the order the assignments were added.
- `gb.category_percent(student, category)` is
  `100 * sum(effective points) / sum(points possible)` over the graded assignments that are not
  dropped, as an exact (unrounded) Decimal. It is `None` when the category has no graded
  assignment for that student.

## Final grade

`gb.final_percent(student)` is the weighted mean of the category percents
(`sum(weight * percent) / sum(weight)`) over the categories whose `category_percent` is not
`None`; the weights are renormalised over those categories only. The result is rounded to 2
decimal places with ROUND_HALF_UP (so 86.665 becomes 86.67). It is `None` when no category has
a graded assignment.

`gb.letter(student)` is `gb.scale.letter_for(gb.final_percent(student))`: the letter is taken
from the **rounded** final percent (a raw 89.996 is shown as 90.00 and gets the 90 letter).
`None` when the final percent is `None`.

## Letter scales

`GradingScale(cutoffs)` takes `(minimum_percent, letter)` pairs. Cutoffs must be strictly
descending and the last one must be 0; letters must be unique non-empty strings; otherwise
`InvalidValue`. `scale.letter_for(percent)` returns the letter of the first cutoff with
`percent >= cutoff` (cutoffs are inclusive); a negative percent raises `InvalidValue`.
`scale.letters` lists the letters in cutoff order.

`DEFAULT_SCALE`: A 93, A- 90, B+ 87, B 83, B- 80, C+ 77, C 73, C- 70, D+ 67, D 63, D- 60, F 0.

## Reports

`round2(value)` rounds a Decimal to 2 places, ROUND_HALF_UP.

`class_report(gb)` returns a dict:

- `"students"`: `(student, final_percent, letter)` tuples, students with a final percent first,
  ordered by final percent descending then name ascending, then students without one
  (`(student, None, None)`) by name ascending. The values equal `gb.final_percent` and
  `gb.letter`.
- `"mean"` and `"median"`: of the students' `final_percent` values (students without one are
  left out; the median of an even count is the mean of the two middle values), rounded with
  `round2`; `None` when no student has a final percent.
- `"distribution"`: `{letter: count}` with every letter of the scale in scale order (zero
  counts included), counting each student's `gb.letter`.

`export_csv(gb)` returns text with `\n` line endings and a trailing newline. Header:
`student,<assignment names in added order>,final,letter`. Then one row per student in added
order: each assignment cell is the effective points rounded with `round2` and printed with
exactly two decimals (`7.50`), `EX` for excused, empty for unrecorded; then the final percent
with two decimals (empty if `None`) and the letter (empty if `None`). No quoting is done.

## Tests

`python -m unittest discover -s tests -t .`
