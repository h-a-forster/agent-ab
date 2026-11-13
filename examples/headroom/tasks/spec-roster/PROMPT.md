Implement `build(workers, shifts, bans=())` in `roster.py` (a stub now): a deterministic
weekly shift-assignment policy. Follow the specification exactly; everything in it is checked.
Standard library only.

## Interface (the dataclasses are already in the stub; keep them)

```python
class RosterError(ValueError): ...

@dataclass(frozen=True)
class Worker:
    id: str
    skills: frozenset[str]
    max_hours: int
    max_shifts: int
    seniority: int = 0
    lead: bool = False
    unavailable: frozenset[int] = frozenset()   # days
    preferred: frozenset[int] = frozenset()     # days

@dataclass(frozen=True)
class Shift:
    id: str
    day: int        # 0..6
    start: int      # hour, 0 <= start < end <= 24
    end: int
    skill: str
    need: int       # workers wanted, >= 1
    lead: bool = False

@dataclass(frozen=True)
class Roster:
    assignments: dict[str, list[str]]           # shift id -> worker ids in pick order
    unfilled: list[tuple[str, int, str]]        # (shift id, missing count, reason)
    hours: dict[str, int]                       # worker id -> hours assigned

def build(workers: list[Worker], shifts: list[Shift],
          bans: list[tuple[str, str]] = ()) -> Roster: ...
```

## Validation

Raise `RosterError` (before assigning anything) when: two workers share an id, or an id is
empty; two shifts share an id, or an id is empty; a shift's `day` is not in `0..6`, or
`start`/`end` violate `0 <= start < end <= 24`, or `need < 1`; a worker's `max_hours`,
`max_shifts` is negative or a day in `unavailable`/`preferred` is not in `0..6`; a ban names
an unknown worker or the same worker twice. All the int fields must be `int` (not `bool`).

## Time

Hours are absolute within the week: a shift occupies `[day*24 + start, day*24 + end)`. The week
does not wrap around (day 6 is not followed by day 0).

## Assignment

Shifts are processed one at a time in order of `(day, start, id)` (ids compared as strings).
Each shift's slots are filled one at a time. For a slot, a worker is **eligible** when all of
these hold:

1. the worker has the shift's `skill` and `day` is not in `unavailable`;
2. the worker is not already on this shift;
3. the worker's assigned shift count is below `max_shifts`, and assigned hours plus this
   shift's length are at most `max_hours`;
4. **rest**: for every shift already assigned to the worker, the two shifts are separated by at
   least 11 hours: this shift starts at least 11 hours after the other ends, or ends at least
   11 hours before the other starts (absolute hours; a gap of exactly 11 is fine);
5. **bans**: the worker is not banned with any worker already on this shift. A ban `(a, b)`
   applies in both directions.
6. **consecutive days**: after adding this shift, the worker would not work on more than 4
   consecutive days (days `d, d+1, ...` each with at least one shift of the worker; no wrap from
   day 6 to day 0). Several shifts on one day count as one day.

Among eligible workers, pick the one that sorts first by:

1. workers whose `preferred` contains the shift's day before the others;
2. fewer hours assigned so far first;
3. higher `seniority` first;
4. `id` ascending (string comparison).

**Lead shifts.** If `shift.lead` is true, the first slot may only go to an eligible worker with
`lead=True` (same ordering among them). If there is none, the shift gets nobody at all and
`(id, need, "nolead")` is recorded. Later slots are open to everyone eligible.

**Shortfall.** When a slot has no eligible worker, filling of that shift stops: the workers
picked so far stay, and `(id, missing, "short")` is recorded, where `missing` is the number of
slots left unfilled.

## Result

- `assignments`: an entry for every shift (an empty list if nobody was assigned).
- `unfilled`: the records above, in processing order.
- `hours`: an entry for every worker (0 if unassigned).
