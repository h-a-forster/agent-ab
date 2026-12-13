"""Access-policy language. See the task description for the specification."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache


class AclError(ValueError):
    """Malformed policy or request."""


@dataclass(frozen=True)
class Decision:
    allowed: bool
    line: int | None


_NAME = re.compile(r"[a-z][a-z0-9_-]*\Z")


def _is_name(s):
    return isinstance(s, str) and bool(_NAME.match(s))


def _segments(path):
    if not isinstance(path, str) or not path.startswith("/"):
        raise AclError("bad path")
    if path == "/":
        return ()
    segs = path[1:].split("/")
    if any(s == "" for s in segs):
        raise AclError("bad path")
    return tuple(segs)


def _seg_regex(seg):
    out = []
    for ch in seg:
        out.append("[^/]*" if ch == "*" else "[^/]" if ch == "?" else re.escape(ch))
    return re.compile("".join(out) + r"\Z", re.S)


class _Rule:
    def __init__(self, line, allow, actions, segs, subjects, conds):
        self.line, self.allow, self.actions, self.subjects, self.conds = line, allow, actions, subjects, conds
        self.segs = segs
        self.res = [None if s == "**" else _seg_regex(s) for s in segs]
        self.literal = sum(1 for s in segs if "*" not in s and "?" not in s)
        self.fixed = sum(1 for s in segs if s != "**")

    def matches(self, path):
        res = self.res

        @lru_cache(maxsize=None)
        def m(i, j):
            if i == len(res):
                return j == len(path)
            if res[i] is None:
                return any(m(i + 1, k) for k in range(j, len(path) + 1))
            return j < len(path) and bool(res[i].match(path[j])) and m(i + 1, j + 1)

        return m(0, 0)


class Policy:
    def __init__(self, default, groups, rules):
        self._default, self._groups, self._rules = default, groups, rules

    @classmethod
    def parse(cls, text: str) -> "Policy":
        default = None
        groups: dict[str, list[str]] = {}
        rules = []
        for no, raw in enumerate(text.split("\n"), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            tok = line.split()
            if tok[0] == "default":
                if len(tok) != 2 or tok[1] not in ("allow", "deny") or default is not None:
                    raise AclError(f"line {no}: bad default")
                default = tok[1] == "allow"
            elif tok[0] == "group":
                if len(tok) < 3 or not tok[1].endswith(":") or not _is_name(tok[1][:-1]):
                    raise AclError(f"line {no}: bad group")
                name = tok[1][:-1]
                if name in groups:
                    raise AclError(f"line {no}: group redefined")
                for mem in tok[2:]:
                    if not _is_name(mem[1:] if mem.startswith("@") else mem):
                        raise AclError(f"line {no}: bad member")
                groups[name] = tok[2:]
            elif tok[0] in ("allow", "deny"):
                rules.append(cls._rule(no, tok))
            else:
                raise AclError(f"line {no}: unknown line")
        for g, mems in groups.items():
            for mem in mems:
                if mem.startswith("@") and mem[1:] not in groups:
                    raise AclError(f"undefined group {mem}")
        for r in rules:
            for s in r.subjects:
                if s.startswith("@") and s[1:] not in groups:
                    raise AclError(f"undefined group {s}")
        members = {}

        def expand(g, stack):
            if g in members:
                return members[g]
            if g in stack:
                raise AclError("group cycle")
            users = set()
            for mem in groups[g]:
                users |= expand(mem[1:], stack | {g}) if mem.startswith("@") else {mem}
            members[g] = users
            return users

        for g in groups:
            expand(g, frozenset())
        return cls(bool(default), members, rules)

    @staticmethod
    def _rule(no, tok):
        if len(tok) < 5 or tok[3] != "to":
            raise AclError(f"line {no}: bad rule")
        acts = tok[1].split(",")
        if acts == ["*"]:
            actions = None
        elif all(_is_name(a) for a in acts):
            actions = frozenset(acts)
        else:
            raise AclError(f"line {no}: bad actions")
        try:
            segs = _segments(tok[2])
        except AclError:
            raise AclError(f"line {no}: bad pattern") from None
        if any("**" in s and s != "**" for s in segs):
            raise AclError(f"line {no}: bad pattern")
        subjects = tok[4].split(",")
        for s in subjects:
            if s != "*" and not _is_name(s[1:] if s.startswith("@") else s):
                raise AclError(f"line {no}: bad subject")
        conds = []
        rest = tok[5:]
        if rest:
            if rest[0] != "if" or len(rest) % 2 != 0:
                raise AclError(f"line {no}: bad condition")
            for k, c in enumerate(rest[1::2]):
                if k and rest[2 * k] != "and":
                    raise AclError(f"line {no}: bad condition")
                if "!=" in c:
                    key, val = c.split("!=", 1)
                    neg = True
                elif "=" in c:
                    key, val = c.split("=", 1)
                    neg = False
                else:
                    raise AclError(f"line {no}: bad condition")
                if not _is_name(key) or not val or "=" in val or "!" in val:
                    raise AclError(f"line {no}: bad condition")
                conds.append((key, val, neg))
        return _Rule(no, tok[0] == "allow", actions, segs, subjects, conds)

    def check(self, user, action, path, attrs=None) -> Decision:
        if user is not None and not _is_name(user):
            raise AclError("bad user")
        if not _is_name(action):
            raise AclError("bad action")
        segs = _segments(path)
        attrs = attrs or {}
        best = None
        for r in self._rules:
            if r.actions is not None and action not in r.actions:
                continue
            rank = -1
            for s in r.subjects:
                if s == "*":
                    rank = max(rank, 0)
                elif user is None:
                    continue
                elif s.startswith("@"):
                    if user in self._groups[s[1:]]:
                        rank = max(rank, 1)
                elif s == user:
                    rank = 2
            if rank < 0:
                continue
            ok = True
            for key, val, neg in r.conds:
                if key not in attrs:
                    ok = False
                    break
                present = attrs[key] == val
                if present == (not neg):
                    continue
                ok = False
                break
            if not ok or not r.matches(segs):
                continue
            key = (r.literal, r.fixed, rank, len(r.conds), 0 if r.allow else 1)
            if best is None or key > best[0]:
                best = (key, r)
        if best is None:
            return Decision(self._default, None)
        return Decision(best[1].allow, best[1].line)
