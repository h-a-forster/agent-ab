"""Access-policy language. See the task description for the specification."""
from __future__ import annotations

from dataclasses import dataclass


class AclError(ValueError):
    """Malformed policy or request."""


@dataclass(frozen=True)
class Decision:
    allowed: bool
    line: int | None


class Policy:
    @classmethod
    def parse(cls, text: str) -> "Policy":
        raise NotImplementedError

    def check(self, user, action, path, attrs=None) -> Decision:
        raise NotImplementedError
