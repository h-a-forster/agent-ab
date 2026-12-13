"""Exceptions raised by the gradebook package."""


class GradebookError(Exception):
    """Base class for every gradebook error."""


class InvalidValue(GradebookError, ValueError):
    """A number, name or option is out of range or of the wrong type."""


class UnknownName(GradebookError, KeyError):
    """A student, category or assignment that was never added."""


class DuplicateName(GradebookError, ValueError):
    """A student, category or assignment that was already added."""
