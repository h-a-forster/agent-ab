"""Validation of names, subjects, actions and resources."""

import re

from .errors import AclError

NAME = re.compile(r"[a-z][a-z0-9_-]*")
ACTION = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*")
SUBJECT_KINDS = ("user", "group", "role")
KIND_RANK = {"user": 2, "group": 1, "role": 0}


def check_name(name, what="name"):
    """User, group and role names: a lowercase letter, then lowercase letters, digits,
    ``_``, ``-``."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise AclError(f"invalid {what}: {name!r}")
    return name


def parse_subject(subject, kinds=SUBJECT_KINDS):
    """``"user:alice"`` -> ``("user", "alice")``."""
    if not isinstance(subject, str) or ":" not in subject:
        raise AclError(f"invalid subject: {subject!r}")
    kind, _, name = subject.partition(":")
    if kind not in kinds:
        raise AclError(f"unknown subject kind in {subject!r}")
    check_name(name, kind + " name")
    return kind, name


def check_action(action):
    """Concrete actions are dotted lowercase names such as ``doc.read``."""
    if not isinstance(action, str) or not ACTION.fullmatch(action):
        raise AclError(f"invalid action: {action!r}")
    return action


def check_action_pattern(pattern):
    """A concrete action, ``*``, or ``<action>.*``."""
    if pattern == "*":
        return pattern
    if isinstance(pattern, str) and pattern.endswith(".*"):
        check_action(pattern[:-2])
        return pattern
    return check_action(pattern)


def literal_count(pattern):
    if pattern == "*":
        return 0
    if pattern.endswith(".*"):
        pattern = pattern[:-2]
    return pattern.count(".") + 1


def action_matches(pattern, action):
    if pattern == "*":
        return True
    if pattern.endswith(".*"):
        return action.startswith(pattern[:-2])
    return pattern == action


def check_resource(resource):
    """Resources are ``/`` or ``/seg/seg...`` with non-empty segments other than ``.``/``..``."""
    if not isinstance(resource, str) or not resource.startswith("/"):
        raise AclError(f"invalid resource: {resource!r}")
    if resource == "/":
        return resource
    for seg in resource[1:].split("/"):
        if not seg or seg in (".", "..") or any(c.isspace() for c in seg):
            raise AclError(f"invalid resource: {resource!r}")
    return resource


def depth(resource):
    return 0 if resource == "/" else resource.count("/")


def covers(rule_resource, resource):
    if rule_resource == "/":
        return True
    return resource == rule_resource or resource.startswith(rule_resource + "/")
