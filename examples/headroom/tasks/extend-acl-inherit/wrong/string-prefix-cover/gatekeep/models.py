"""Value objects."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    """``subject`` (``user:``/``group:``/``role:<name>``) is allowed or denied ``action``
    (or an action pattern) on ``resource`` and everything below it."""

    subject: str
    action: str
    resource: str
    effect: str = "allow"

    def __str__(self):
        return f"{self.effect} {self.subject} {self.action} {self.resource}"


@dataclass(frozen=True)
class Decision:
    allowed: bool
    rule: object = None
