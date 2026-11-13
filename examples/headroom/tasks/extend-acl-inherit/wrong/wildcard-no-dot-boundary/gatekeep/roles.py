"""Roles and their inheritance graph."""

from .errors import AclError, CycleError, UnknownSubjectError
from .names import check_name


class Roles:
    def __init__(self):
        self._parents = {}  # role -> list of parents, insertion order

    def require(self, name):
        if name not in self._parents:
            raise UnknownSubjectError(f"unknown role {name!r}")

    def has(self, name):
        return name in self._parents

    def names(self):
        return list(self._parents)

    def parents(self, name):
        self.require(name)
        return list(self._parents[name])

    def add(self, name, inherits=()):
        check_name(name, "role name")
        inherits = list(inherits)
        if name in self._parents:
            raise AclError(f"role {name!r} already exists")
        for parent in inherits:
            self.require(parent)
        if len(set(inherits)) != len(inherits):
            raise AclError("duplicate parent role")
        self._parents[name] = inherits

    def inherit(self, role, parent):
        self.require(role)
        self.require(parent)
        if parent in self._parents[role]:
            return
        if role == parent or role in self.ancestors([parent]):
            raise CycleError(f"{role!r} inheriting {parent!r} would create a cycle")
        self._parents[role].append(parent)

    def ancestors(self, roles):
        """The given roles plus all their ancestors."""
        seen = set()
        stack = list(roles)
        while stack:
            role = stack.pop()
            if role in seen:
                continue
            seen.add(role)
            stack.extend(self._parents[role])
        return seen
