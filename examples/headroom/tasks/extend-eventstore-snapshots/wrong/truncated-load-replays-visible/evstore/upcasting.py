"""Upcasters: functions that turn old versions of an event's data into newer ones."""

from __future__ import annotations

import copy
import dataclasses

from .errors import EventStoreError, UpcastError
from .events import RecordedEvent, check_json


class Upcasters:
    """Per event type, a chain of steps from schema version 1 upwards."""

    def __init__(self):
        self._steps: dict[str, list] = {}

    def register(self, event_type: str, from_version: int, fn) -> None:
        steps = self._steps.setdefault(event_type, [])
        if isinstance(from_version, bool) or not isinstance(from_version, int) \
                or from_version != len(steps) + 1:
            raise ValueError(f"{event_type}: next upcaster must start at version {len(steps) + 1}")
        steps.append(fn)

    def latest(self, event_type: str) -> int:
        return len(self._steps.get(event_type, ())) + 1

    def upcast(self, event: RecordedEvent) -> RecordedEvent:
        steps = self._steps.get(event.type, ())
        data, version = event.data, event.schema_version
        while 1 <= version <= len(steps):
            result = steps[version - 1](copy.deepcopy(data))
            if not isinstance(result, dict):
                raise UpcastError(f"{event.type} v{version}: upcaster did not return a dict")
            try:
                check_json(result, f"{event.type}.data")
            except EventStoreError as exc:
                raise UpcastError(str(exc)) from None
            data, version = result, version + 1
        if version == event.schema_version:
            return event
        return dataclasses.replace(event, data=copy.deepcopy(data), schema_version=version)
