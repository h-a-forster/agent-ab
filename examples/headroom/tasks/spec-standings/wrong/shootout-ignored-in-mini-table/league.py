"""League table. See the task description for the specification."""
from __future__ import annotations

import re
from dataclasses import dataclass


class LeagueError(ValueError):
    """Malformed results file."""


@dataclass(frozen=True)
class Row:
    team: str
    played: int
    won: int
    drawn: int
    lost: int
    gf: int
    ga: int
    gd: int
    points: int


_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_NUM = re.compile(r"[0-9]+\Z")
_SCORE = re.compile(r"([0-9]+)-([0-9]+)\Z")
_PENS = re.compile(r"p([0-9]+)-([0-9]+)\Z")


def _name(tok):
    if not _NAME.match(tok) or tok == "deduct":
        raise LeagueError(f"bad team name {tok!r}")
    return tok


def _match_points(hg, ag, pens):
    if hg > ag:
        return 3, 0
    if hg < ag:
        return 0, 3
    if pens is None:
        return 1, 1
    return (2, 1) if pens[0] > pens[1] else (1, 2)


def standings(text: str) -> list[Row]:
    teams = None
    matches = []  # (home, away, hg, ag, pens or None, walkover)
    fixtures = set()
    deductions = {}
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tok = line.split()
        if teams is None:
            if tok[0] != "teams:" or len(tok) < 2:
                raise LeagueError("missing header")
            names = [_name(t) for t in tok[1:]]
            if len(set(names)) != len(names):
                raise LeagueError("duplicate team")
            teams = names
            continue
        if tok[0] == "teams:":
            raise LeagueError("second header")
        if tok[0] == "deduct":
            if len(tok) != 3 or tok[1] not in teams or not _NUM.match(tok[2]) or int(tok[2]) < 1:
                raise LeagueError("bad deduction")
            deductions[tok[1]] = deductions.get(tok[1], 0) + int(tok[2])
            continue
        if len(tok) not in (3, 4):
            raise LeagueError("bad line")
        home, mid, away = _name(tok[0]), tok[1], _name(tok[2])
        if home not in teams or away not in teams or home == away:
            raise LeagueError("bad teams")
        if (home, away) in fixtures:
            raise LeagueError("duplicate fixture")
        if mid == "W/O":
            if len(tok) != 3:
                raise LeagueError("bad walkover")
            matches.append((home, away, 3, 0, None, True))
        else:
            m = _SCORE.match(mid)
            if not m:
                raise LeagueError("bad score")
            hg, ag = int(m.group(1)), int(m.group(2))
            pens = None
            if len(tok) == 4:
                p = _PENS.match(tok[3])
                if not p or hg != ag:
                    raise LeagueError("bad shootout")
                pens = int(p.group(1)), int(p.group(2))
                if pens[0] == pens[1]:
                    raise LeagueError("bad shootout")
            matches.append((home, away, hg, ag, pens, False))
        fixtures.add((home, away))
    if teams is None:
        raise LeagueError("missing header")

    st = {t: dict(played=0, won=0, drawn=0, lost=0, gf=0, ga=0, points=0, away=0) for t in teams}
    for home, away, hg, ag, pens, wo in matches:
        h, a = st[home], st[away]
        for s, f, g in ((h, hg, ag), (a, ag, hg)):
            s["played"] += 1
            s["gf"] += f
            s["ga"] += g
            if f > g:
                s["won"] += 1
            elif f < g:
                s["lost"] += 1
            else:
                s["drawn"] += 1
        a["away"] += ag
        hp, ap = _match_points(hg, ag, pens)
        h["points"] += hp
        a["points"] += ap
        if wo:
            a["points"] -= 1
    for t, n in deductions.items():
        st[t]["points"] -= n

    def mini_order(group):
        mini = {t: [0, 0, 0] for t in group}
        for home, away, hg, ag, pens, wo in matches:
            if wo or home not in mini or away not in mini:
                continue
            hp, ap = _match_points(hg, ag, None)
            mini[home][0] += hp
            mini[away][0] += ap
            mini[home][1] += hg - ag
            mini[away][1] += ag - hg
            mini[home][2] += hg
            mini[away][2] += ag
        key = lambda t: tuple(mini[t])
        ordered = sorted(group, key=key, reverse=True)
        out = []
        i = 0
        while i < len(ordered):
            j = i
            while j < len(ordered) and key(ordered[j]) == key(ordered[i]):
                j += 1
            sub = ordered[i:j]
            if len(sub) == 1:
                out += sub
            elif len(sub) < len(group):
                out += mini_order(sub)
            else:
                out += sorted(sub, key=lambda t: (-(st[t]["gf"] - st[t]["ga"]), -st[t]["gf"],
                                                  -st[t]["away"], -st[t]["won"], t))
            i = j
        return out

    by_points = sorted(teams, key=lambda t: -st[t]["points"])
    order = []
    i = 0
    while i < len(by_points):
        j = i
        while j < len(by_points) and st[by_points[j]]["points"] == st[by_points[i]]["points"]:
            j += 1
        grp = by_points[i:j]
        order += grp if len(grp) == 1 else mini_order(grp)
        i = j
    return [Row(t, s["played"], s["won"], s["drawn"], s["lost"], s["gf"], s["ga"],
                s["gf"] - s["ga"], s["points"])
            for t in order for s in [st[t]]]
