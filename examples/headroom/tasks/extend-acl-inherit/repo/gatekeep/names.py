"""Validation of names, subjects, actions and resources."""

import re

from .errors import AclError

NAME = re.compile(r"[a-z][a-z0-9_-]*")
ACTION = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*")
SUBJECT_KINDS = ("user", "group")


def check_name(name, what="name"):
    """User and group names: a lowercase letter, then lowercase letters, digits, ``_``, ``-``."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise AclError(f"invalid {what}: {name!r}")
    return name


def parse_subject(subject):
    """``"user:alice"`` -> ``("user", "alice")``."""
    if not isinstance(subject, str) or ":" not in subject:
        raise AclError(f"invalid subject: {subject!r}")
    kind, _, name = subject.partition(":")
    if kind not in SUBJECT_KINDS:
        raise AclError(f"unknown subject kind in {subject!r}")
    check_name(name, kind + " name")
    return kind, name


def check_action(action):
    """Actions are dotted lowercase names such as ``doc.read``."""
    if not isinstance(action, str) or not ACTION.fullmatch(action):
        raise AclError(f"invalid action: {action!r}")
    return action


def check_resource(resource):
    """Resources are non-empty strings without whitespace, matched exactly."""
    if not isinstance(resource, str) or not resource or any(c.isspace() for c in resource):
        raise AclError(f"invalid resource: {resource!r}")
    return resource
