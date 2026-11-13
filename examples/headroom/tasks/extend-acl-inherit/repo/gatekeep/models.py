"""Value objects."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    """``subject`` grants ``action`` on ``resource``. ``subject`` is ``user:<name>`` or
    ``group:<name>``."""

    subject: str
    action: str
    resource: str

    def __str__(self):
        return f"allow {self.subject} {self.action} {self.resource}"
