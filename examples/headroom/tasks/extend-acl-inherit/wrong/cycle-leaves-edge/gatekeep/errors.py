"""Exceptions raised by gatekeep."""


class AclError(Exception):
    """Base class: an invalid name, an unknown subject, a malformed policy, ..."""


class UnknownSubjectError(AclError):
    """A user, group or role that has not been added."""


class CycleError(AclError):
    """Role inheritance would become cyclic."""


class PolicyFormatError(AclError):
    """A policy text could not be loaded. ``line`` is the 1-based line number."""

    def __init__(self, message, line):
        super().__init__(f"line {line}: {message}")
        self.line = line
