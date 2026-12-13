"""Event records: what callers append and what the store hands back."""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from .errors import EventStoreError


def check_json(value, where: str) -> None:
    """Raise ``EventStoreError`` unless ``value`` is plain JSON data.

    Allowed: ``None``, ``bool``, ``int``, finite ``float``, ``str``, lists of allowed values
    and dicts with ``str`` keys and allowed values.
    """
    if value is None or isinstance(value, (bool, int, str)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise EventStoreError(f"{where}: non-finite number")
        return
    if isinstance(value, list):
        for i, item in enumerate(value):
            check_json(item, f"{where}[{i}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise EventStoreError(f"{where}: dict keys must be strings")
            check_json(item, f"{where}.{key}")
        return
    raise EventStoreError(f"{where}: {type(value).__name__} is not JSON data")


@dataclass(frozen=True)
class EventData:
    """An event to append: a type name, a JSON object payload and optional metadata."""

    type: str
    data: dict
    metadata: dict = field(default_factory=dict)
    schema_version: int = 1

    def validate(self) -> None:
        if not isinstance(self.type, str) or not self.type:
            raise EventStoreError("event type must be a non-empty string")
        if not isinstance(self.data, dict):
            raise EventStoreError(f"{self.type}: data must be a dict")
        if not isinstance(self.metadata, dict):
            raise EventStoreError(f"{self.type}: metadata must be a dict")
        sv = self.schema_version
        if isinstance(sv, bool) or not isinstance(sv, int) or sv < 1:
            raise EventStoreError(f"{self.type}: schema_version must be an int >= 1")
        check_json(self.data, f"{self.type}.data")
        check_json(self.metadata, f"{self.type}.metadata")


@dataclass(frozen=True)
class RecordedEvent:
    """An event as stored.

    ``version`` is its 0-based index within its stream, ``position`` its 0-based index in
    the global log of all streams.
    """

    stream_id: str
    version: int
    position: int
    type: str
    data: dict
    metadata: dict
    schema_version: int = 1

    def copy(self) -> "RecordedEvent":
        """A copy whose ``data`` and ``metadata`` share nothing with this one."""
        return RecordedEvent(self.stream_id, self.version, self.position, self.type,
                             copy.deepcopy(self.data), copy.deepcopy(self.metadata),
                             self.schema_version)
