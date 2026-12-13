"""Aggregates rebuilt by replaying their stream, and a repository to load and save them."""

from __future__ import annotations

import copy

from .errors import AggregateError
from .events import EventData, RecordedEvent
from .store import NO_STREAM, EventStore


class Aggregate:
    """Base class for event-sourced aggregates.

    Subclasses define ``when_<EventType>(self, data)`` for every event type they handle;
    ``data`` is a private copy of the event's payload. State changes only through those
    handlers, both when replaying stored events and when raising new ones.

    ``version`` is the stream version of the last stored event applied (-1 for a new
    aggregate). Events raised since the last save are in ``pending_events`` and are already
    applied to the state.
    """

    def __init__(self, aggregate_id: str):
        if not isinstance(aggregate_id, str) or not aggregate_id:
            raise AggregateError("aggregate id must be a non-empty string")
        self.id = aggregate_id
        self.version = -1
        self._pending: list[EventData] = []

    @property
    def pending_events(self) -> list:
        return list(self._pending)

    def _dispatch(self, event_type: str, data: dict) -> None:
        handler = getattr(self, "when_" + event_type, None)
        if handler is None:
            raise AggregateError(f"{type(self).__name__} has no handler for {event_type}")
        handler(copy.deepcopy(data))

    def raise_event(self, event_type: str, data: dict, metadata=None) -> None:
        """Record a new event: apply it to the state now, store it on the next save."""
        event = EventData(event_type, copy.deepcopy(data), dict(metadata or {}))
        event.validate()
        self._dispatch(event_type, data)
        self._pending.append(event)

    def apply(self, event: RecordedEvent) -> None:
        """Apply one stored event during replay; its version must be the next one."""
        if event.version != self.version + 1:
            raise AggregateError(
                f"{self.id}: expected version {self.version + 1}, got {event.version}")
        self._dispatch(event.type, event.data)
        self.version = event.version

    def mark_saved(self, version: int) -> None:
        self._pending.clear()
        self.version = version


class Repository:
    """Loads and saves aggregates of one class, each in stream ``f"{prefix}-{id}"``."""

    def __init__(self, store: EventStore, aggregate_cls, prefix: str):
        if not isinstance(prefix, str) or not prefix:
            raise ValueError("prefix must be a non-empty string")
        self.store = store
        self.aggregate_cls = aggregate_cls
        self.prefix = prefix

    def stream_id(self, aggregate_id: str) -> str:
        return f"{self.prefix}-{aggregate_id}"

    def exists(self, aggregate_id: str) -> bool:
        return self.store.stream_version(self.stream_id(aggregate_id)) != NO_STREAM

    def load(self, aggregate_id: str):
        """Rebuild the aggregate by replaying its whole stream.

        ``StreamNotFoundError`` if it has no events.
        """
        aggregate = self.aggregate_cls(aggregate_id)
        for event in self.store.read_stream(self.stream_id(aggregate_id)):
            aggregate.apply(event)
        return aggregate

    def save(self, aggregate) -> int:
        """Append the pending events, expecting the version the aggregate was loaded at.

        Returns the new version. With no pending events nothing is appended. On
        ``ConcurrencyError`` the aggregate is left unchanged (its events stay pending).
        """
        pending = aggregate.pending_events
        if not pending:
            return aggregate.version
        expected = aggregate.version if aggregate.version >= 0 else NO_STREAM
        new_version = self.store.append(self.stream_id(aggregate.id), pending, expected)
        aggregate.mark_saved(new_version)
        return new_version
