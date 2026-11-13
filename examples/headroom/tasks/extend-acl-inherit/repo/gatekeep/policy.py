"""The access policy: a directory plus allow rules."""

from .audit import AuditLog
from .directory import Directory
from .errors import UnknownSubjectError
from .models import Rule
from .names import check_action, check_resource, parse_subject


class Policy:
    """Default deny: a user may perform an action on a resource only if an allow rule for
    the user, or for one of the user's groups, names exactly that action and resource."""

    def __init__(self, audit_limit=None):
        self.directory = Directory()
        self._rules = []
        self.audit = None if audit_limit is None else AuditLog(audit_limit)

    # -- directory passthroughs -----------------------------------------------------

    def add_group(self, name):
        self.directory.add_group(name)

    def add_user(self, name, groups=()):
        self.directory.add_user(name, groups)

    def add_member(self, user, group):
        self.directory.add_member(user, group)

    def remove_member(self, user, group):
        self.directory.remove_member(user, group)

    # -- rules ----------------------------------------------------------------------

    def _rule(self, subject, action, resource):
        kind, name = parse_subject(subject)
        check_action(action)
        check_resource(resource)
        if not self.directory.has(kind, name):
            raise UnknownSubjectError(f"unknown {kind} {name!r}")
        return Rule(subject, action, resource)

    def allow(self, subject, action, resource):
        """Add an allow rule and return it. Adding an identical rule again is a no-op that
        returns the existing rule (which keeps its original place in ``rules()``)."""
        rule = self._rule(subject, action, resource)
        for existing in self._rules:
            if existing == rule:
                return existing
        self._rules.append(rule)
        return rule

    def revoke(self, subject, action, resource):
        """Remove the rule with exactly these fields; return how many rules were removed."""
        before = len(self._rules)
        self._rules = [r for r in self._rules
                       if (r.subject, r.action, r.resource) != (subject, action, resource)]
        return before - len(self._rules)

    def rules(self):
        """All rules in the order they were added."""
        return list(self._rules)

    # -- decisions ------------------------------------------------------------------

    def subjects_of(self, user):
        """The subject strings that apply to ``user``: the user, then its groups."""
        return ["user:" + user] + ["group:" + g for g in self.directory.groups_of(user)]

    def _decide(self, user, action, resource):
        subjects = set(self.subjects_of(user))
        return any(r.subject in subjects and r.action == action and r.resource == resource
                   for r in self._rules)

    def check(self, user, action, resource):
        """True if ``user`` may perform ``action`` on ``resource``. Recorded in the audit
        log when there is one."""
        check_action(action)
        check_resource(resource)
        allowed = self._decide(user, action, resource)
        if self.audit is not None:
            self.audit.record(user, action, resource, allowed)
        return allowed

    def who_can(self, action, resource):
        """Sorted names of the users for whom ``check`` is true (never audited)."""
        check_action(action)
        check_resource(resource)
        return sorted(u for u in self.directory.users() if self._decide(u, action, resource))
