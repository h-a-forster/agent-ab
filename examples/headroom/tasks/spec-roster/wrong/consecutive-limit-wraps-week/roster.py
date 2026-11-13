"""Weekly shift-assignment policy. See the task description for the specification."""
from __future__ import annotations

from dataclasses import dataclass


class RosterError(ValueError):
    """Invalid workers, shifts or bans."""


@dataclass(frozen=True)
class Worker:
    id: str
    skills: frozenset[str]
    max_hours: int
    max_shifts: int
    seniority: int = 0
    lead: bool = False
    unavailable: frozenset[int] = frozenset()
    preferred: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Shift:
    id: str
    day: int
    start: int
    end: int
    skill: str
    need: int
    lead: bool = False


@dataclass(frozen=True)
class Roster:
    assignments: dict[str, list[str]]
    unfilled: list[tuple[str, int, str]]
    hours: dict[str, int]


def _isint(v):
    return type(v) is int


def _validate(workers, shifts, bans):
    ids = set()
    for w in workers:
        if not isinstance(w.id, str) or not w.id or w.id in ids:
            raise RosterError("bad worker id")
        ids.add(w.id)
        if not all(_isint(v) for v in (w.max_hours, w.max_shifts, w.seniority)):
            raise RosterError("bad worker field")
        if w.max_hours < 0 or w.max_shifts < 0:
            raise RosterError("negative limit")
        for d in list(w.unavailable) + list(w.preferred):
            if not _isint(d) or not 0 <= d <= 6:
                raise RosterError("bad day")
    sids = set()
    for s in shifts:
        if not isinstance(s.id, str) or not s.id or s.id in sids:
            raise RosterError("bad shift id")
        sids.add(s.id)
        if not all(_isint(v) for v in (s.day, s.start, s.end, s.need)):
            raise RosterError("bad shift field")
        if not 0 <= s.day <= 6 or not 0 <= s.start < s.end <= 24 or s.need < 1:
            raise RosterError("bad shift")
    for a, b in bans:
        if a not in ids or b not in ids or a == b:
            raise RosterError("bad ban")


def build(workers: list[Worker], shifts: list[Shift], bans: list[tuple[str, str]] = ()) -> Roster:
    workers, shifts, bans = list(workers), list(shifts), list(bans)
    _validate(workers, shifts, bans)
    banned = {w.id: set() for w in workers}
    for a, b in bans:
        banned[a].add(b)
        banned[b].add(a)
    hours = {w.id: 0 for w in workers}
    taken = {w.id: [] for w in workers}  # list of (abs_start, abs_end)
    assignments = {s.id: [] for s in shifts}
    unfilled = []

    def eligible(w, s, on):
        a0, a1 = s.day * 24 + s.start, s.day * 24 + s.end
        if s.skill not in w.skills or s.day in w.unavailable or w.id in on:
            return False
        if len(taken[w.id]) >= w.max_shifts or hours[w.id] + (s.end - s.start) > w.max_hours:
            return False
        for b0, b1 in taken[w.id]:
            if not (a0 >= b1 + 11 or a1 + 11 <= b0):
                return False
        if any(o in banned[w.id] for o in on):
            return False
        days = {b0 // 24 for b0, _ in taken[w.id]} | {s.day}
        lo = hi = s.day
        while lo - 1 in days:
            lo -= 1
        while (hi + 1) % 7 in days and hi - lo < 7:
            hi += 1
        return hi - lo + 1 <= 4

    def key(w, s):
        return (0 if s.day in w.preferred else 1, hours[w.id], -w.seniority, w.id)

    for s in sorted(shifts, key=lambda s: (s.day, s.start, s.id)):
        on = assignments[s.id]
        for slot in range(s.need):
            cands = [w for w in workers if eligible(w, s, on)]
            if slot == 0 and s.lead:
                cands = [w for w in cands if w.lead]
                if not cands:
                    unfilled.append((s.id, s.need, "nolead"))
                    break
            if not cands:
                unfilled.append((s.id, s.need - slot, "short"))
                break
            w = min(cands, key=lambda w: key(w, s))
            on.append(w.id)
            hours[w.id] += s.end - s.start
            taken[w.id].append((s.day * 24 + s.start, s.day * 24 + s.end))
    return Roster(assignments, unfilled, hours)
