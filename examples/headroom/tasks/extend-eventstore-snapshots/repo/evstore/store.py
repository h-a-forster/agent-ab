"""The in-memory event store: append-only streams plus one global log."""

from __future__ import annotations

import copy

from .errors import ConcurrencyError, EventStoreError, StreamNotFoundError
from .events import EventData, RecordedEvent

ANY = -2
"""Expected version that accepts any current state of the stream."""

NO_STREAM = -1
"""Expected version meaning the stream must not have any events yet."""


def _check_stream_id(stream_id) -> None:
    if not isinstance(stream_id, str) or not stream_id:
        raise EventStoreError("stream id must be a non-empty string")


def _check_count(name: str, value, minimum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an int >= {minimum}")


class EventStore:
    """Append-only event streams with optimistic concurrency.

    Every stored event belongs to one stream and also to the global log. See the README for
    the invariants this class keeps.
    """

    def __init__(self):
        self._streams: dict[str, list[RecordedEvent]] = {}
        self._log: list[RecordedEvent] = []
        self._subscribers: list = []
        self.subscriber_errors: list = []

    # -- writing -------------------------------------------------------------------------
    def append(self, stream_id: str, events, expected_version: int = ANY) -> int:
        """Append ``events`` (``EventData``) to a stream atomically; return its new version.

        ``expected_version`` is ``ANY``, ``NO_STREAM`` or the version the stream must have
        now (the version of its last event). A mismatch raises ``ConcurrencyError``. Nothing
        is stored unless every event is valid and the version check passes. An empty
        ``events`` list stores nothing, does not create the stream and returns the current
        version (after the version check).
        """
        _check_stream_id(stream_id)
        events = list(events)
        for ev in events:
            if not isinstance(ev, EventData):
                raise EventStoreError("append() takes EventData objects")
            ev.validate()
        if expected_version != ANY:
            if isinstance(expected_version, bool) or not isinstance(expected_version, int) \
                    or expected_version < NO_STREAM:
                raise ValueError("expected_version must be ANY, NO_STREAM or a version >= 0")
        current = self.stream_version(stream_id)
        if expected_version != ANY and expected_version != current:
            raise ConcurrencyError(stream_id, expected_version, current)
        if not events:
            return current
        stream = self._streams.setdefault(stream_id, [])
        recorded = []
        for ev in events:
            rec = RecordedEvent(stream_id, len(stream), len(self._log), ev.type,
                                copy.deepcopy(ev.data), copy.deepcopy(ev.metadata))
            stream.append(rec)
            self._log.append(rec)
            recorded.append(rec)
        self._notify(recorded)
        return len(stream) - 1

    # -- reading -------------------------------------------------------------------------
    def stream_version(self, stream_id: str) -> int:
        """The version of the stream's last event, or ``NO_STREAM`` (-1) if it has none."""
        _check_stream_id(stream_id)
        stream = self._streams.get(stream_id)
        return len(stream) - 1 if stream else NO_STREAM

    def read_stream(self, stream_id: str, from_version: int = 0, max_count=None) -> list:
        """Events of one stream with ``version >= from_version``, oldest first.

        At most ``max_count`` events if given. ``StreamNotFoundError`` if the stream has no
        events. Returned events are copies.
        """
        _check_stream_id(stream_id)
        _check_count("from_version", from_version, 0)
        if max_count is not None:
            _check_count("max_count", max_count, 0)
        stream = self._streams.get(stream_id)
        if not stream:
            raise StreamNotFoundError(f"no stream {stream_id!r}")
        selected = stream[from_version:]
        if max_count is not None:
            selected = selected[:max_count]
        return [ev.copy() for ev in selected]

    def read_all(self, from_position: int = 0, max_count=None) -> list:
        """Events of all streams with ``position >= from_position``, in position order."""
        _check_count("from_position", from_position, 0)
        if max_count is not None:
            _check_count("max_count", max_count, 0)
        selected = self._log[from_position:]
        if max_count is not None:
            selected = selected[:max_count]
        return [ev.copy() for ev in selected]

    def streams(self) -> list:
        """Ids of all streams that have events, in the order they were created."""
        return list(self._streams)

    def __len__(self) -> int:
        return len(self._log)

    # -- subscriptions -------------------------------------------------------------------
    def subscribe(self, callback):
        """Call ``callback(events)`` after every successful non-empty append.

        ``events`` is the list of events that append stored (copies). Callbacks run in
        subscription order after the append is complete; an exception from a callback is
        appended to ``subscriber_errors`` and does not stop the other callbacks or undo the
        append. Returns a function that cancels the subscription.
        """
        token = [callback]
        self._subscribers.append(token)

        def unsubscribe():
            if token in self._subscribers:
                self._subscribers.remove(token)

        return unsubscribe

    def _notify(self, recorded: list) -> None:
        for token in list(self._subscribers):
            try:
                token[0]([ev.copy() for ev in recorded])
            except Exception as exc:  # noqa: BLE001 - recorded for the caller to inspect
                self.subscriber_errors.append(exc)
