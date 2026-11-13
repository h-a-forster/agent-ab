"""Plain-text policy files.

One statement per line; ``#`` starts a comment; blank lines are ignored; fields are
separated by runs of spaces or tabs::

    group dev
    user alice dev ops        # user name, then the groups it belongs to
    member bob dev
    allow group:dev doc.read /docs

Names must be declared before they are used.
"""

from .errors import AclError, PolicyFormatError
from .policy import Policy


def _strip(line):
    return line.split("#", 1)[0].strip()


def load_policy(text):
    """Build a ``Policy`` from ``text``. Any problem raises ``PolicyFormatError`` with the
    line number; an ``AclError`` raised by a statement is reported the same way."""
    policy = Policy()
    for number, raw in enumerate(text.splitlines(), start=1):
        line = _strip(raw)
        if not line:
            continue
        words = line.split()
        keyword, args = words[0], words[1:]
        try:
            _apply(policy, keyword, args)
        except PolicyFormatError:
            raise
        except AclError as exc:
            raise PolicyFormatError(str(exc), number) from exc
        except _Malformed as exc:
            raise PolicyFormatError(str(exc), number) from None
    return policy


class _Malformed(Exception):
    pass


def _arity(keyword, args, n, at_least=False):
    if (len(args) < n) if at_least else (len(args) != n):
        raise _Malformed(f"{keyword!r} takes {'at least ' if at_least else ''}{n} arguments")


def _apply(policy, keyword, args):
    if keyword == "group":
        _arity(keyword, args, 1)
        policy.add_group(args[0])
    elif keyword == "user":
        _arity(keyword, args, 1, at_least=True)
        policy.add_user(args[0], args[1:])
    elif keyword == "member":
        _arity(keyword, args, 2)
        policy.add_member(args[0], args[1])
    elif keyword == "allow":
        _arity(keyword, args, 3)
        policy.allow(*args)
    elif keyword == "deny":
        _arity(keyword, args, 3)
        policy.deny(*args)
    elif keyword == "role":
        _arity(keyword, args, 1, at_least=True)
        policy.add_role(args[0], args[1:])
    elif keyword == "inherit":
        _arity(keyword, args, 2)
        policy.inherit(args[0], args[1])
    elif keyword == "assign":
        _arity(keyword, args, 2)
        policy.assign(args[0], args[1])
    else:
        raise _Malformed(f"unknown statement {keyword!r}")


def dump_policy(policy):
    """Text that ``load_policy`` turns back into an equivalent policy."""
    out = []
    for group in policy.directory.groups():
        out.append(f"group {group}")
    for user in policy.directory.users():
        out.append(" ".join(["user", user] + policy.directory.groups_of(user)))
    for role in policy.roles.names():
        out.append(f"role {role}")
    for role in policy.roles.names():
        for parent in policy.roles.parents(role):
            out.append(f"inherit {role} {parent}")
    for subject, role in policy.assignments():
        out.append(f"assign {subject} {role}")
    for rule in policy.rules():
        out.append(str(rule))
    return "".join(line + "\n" for line in out)
