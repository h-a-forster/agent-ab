"""Users, groups and memberships."""

from .errors import AclError, UnknownSubjectError
from .names import check_name


class Directory:
    """Users and groups, both kept in insertion order. Groups are flat (no nesting)."""

    def __init__(self):
        self._users = {}  # name -> list of group names, in the order joined
        self._groups = {}  # name -> None (ordered set)

    def add_group(self, name):
        check_name(name, "group name")
        if name in self._groups:
            raise AclError(f"group {name!r} already exists")
        self._groups[name] = None

    def add_user(self, name, groups=()):
        check_name(name, "user name")
        groups = list(groups)
        if name in self._users:
            raise AclError(f"user {name!r} already exists")
        for group in groups:
            self.require_group(group)
        if len(set(groups)) != len(groups):
            raise AclError("duplicate group in membership list")
        self._users[name] = groups

    def add_member(self, user, group):
        """Add ``user`` to ``group`` (no-op if already a member)."""
        self.require_user(user)
        self.require_group(group)
        if group not in self._users[user]:
            self._users[user].append(group)

    def remove_member(self, user, group):
        self.require_user(user)
        self.require_group(group)
        if group in self._users[user]:
            self._users[user].remove(group)

    def require_user(self, name):
        if name not in self._users:
            raise UnknownSubjectError(f"unknown user {name!r}")

    def require_group(self, name):
        if name not in self._groups:
            raise UnknownSubjectError(f"unknown group {name!r}")

    def has(self, kind, name):
        return name in (self._users if kind == "user" else self._groups)

    def users(self):
        return list(self._users)

    def groups(self):
        return list(self._groups)

    def groups_of(self, user):
        self.require_user(user)
        return list(self._users[user])

    def members(self, group):
        self.require_group(group)
        return [u for u, groups in self._users.items() if group in groups]
