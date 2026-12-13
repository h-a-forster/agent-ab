"""The access policy: a directory, roles, and allow/deny rules."""

from .audit import AuditLog
from .directory import Directory
from .errors import AclError, UnknownSubjectError
from .models import Decision, Rule
from .names import (KIND_RANK, action_matches, check_action, check_action_pattern,
                    check_resource, covers, depth, literal_count, parse_subject)
from .roles import Roles


class Policy:
    """Default deny; the most specific applicable rule decides (see README)."""

    def __init__(self, audit_limit=None):
        self.directory = Directory()
        self.roles = Roles()
        self._assigned = {}  # "user:x" / "group:x" -> list of roles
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

    # -- roles ----------------------------------------------------------------------

    def add_role(self, name, inherits=()):
        self.roles.add(name, inherits)

    def inherit(self, role, parent):
        self.roles.inherit(role, parent)

    def _require(self, kind, name):
        if kind == "role":
            self.roles.require(name)
        elif not self.directory.has(kind, name):
            raise UnknownSubjectError(f"unknown {kind} {name!r}")

    def assign(self, subject, role):
        kind, name = parse_subject(subject, ("user", "group"))
        self._require(kind, name)
        self.roles.require(role)
        roles = self._assigned.setdefault(subject, [])
        if role not in roles:
            roles.append(role)

    def assignments(self):
        return [(s, r) for s, roles in self._assigned.items() for r in roles]

    # -- rules ----------------------------------------------------------------------

    def _rule(self, subject, action, resource, effect):
        kind, name = parse_subject(subject)
        check_action_pattern(action)
        check_resource(resource)
        self._require(kind, name)
        return Rule(subject, action, resource, effect)

    def _add(self, rule):
        for existing in self._rules:
            if existing == rule:
                return existing
        self._rules.append(rule)
        return rule

    def allow(self, subject, action, resource):
        return self._add(self._rule(subject, action, resource, "allow"))

    def deny(self, subject, action, resource):
        return self._add(self._rule(subject, action, resource, "deny"))

    def revoke(self, subject, action, resource):
        """Remove the rules (both effects) with exactly these fields; return the count."""
        before = len(self._rules)
        self._rules = [r for r in self._rules
                       if (r.subject, r.action, r.resource) != (subject, action, resource)]
        return before - len(self._rules)

    def rules(self):
        return list(self._rules)

    # -- decisions ------------------------------------------------------------------

    def subjects_of(self, user):
        """The subject strings that apply to ``user``: user, groups, then roles."""
        groups = self.directory.groups_of(user)
        direct = ["user:" + user] + ["group:" + g for g in groups]
        assigned = [r for s in direct for r in self._assigned.get(s, ())]
        roles = self.roles.ancestors(assigned)
        return direct + ["role:" + r for r in sorted(roles)]

    def _decide(self, user, action, resource):
        subjects = set(self.subjects_of(user))
        best, best_key = None, None
        for index, rule in enumerate(self._rules):
            if (rule.subject not in subjects or not action_matches(rule.action, action)
                    or not covers(rule.resource, resource)):
                continue
            key = (depth(rule.resource), literal_count(rule.action),
                   KIND_RANK[rule.subject.partition(":")[0]],
                   rule.effect == "deny", -index)
            if best_key is None or key > best_key:
                best, best_key = rule, key
        if best is None:
            return Decision(False, None)
        return Decision(best.effect == "allow", best)

    def _query(self, action, resource):
        check_action(action)
        check_resource(resource)

    def explain(self, user, action, resource):
        self._query(action, resource)
        decision = self._decide(user, action, resource)
        if self.audit is not None:
            self.audit.record(user, action, resource, decision.allowed, rule=decision.rule)
        return decision

    def check(self, user, action, resource):
        return self.explain(user, action, resource).allowed

    def who_can(self, action, resource):
        self._query(action, resource)
        return sorted(u for u in self.directory.users()
                      if self._decide(u, action, resource).allowed)
