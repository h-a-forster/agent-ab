"""The in-memory event store: append-only streams plus one global log."""

from __future__ import annotations

import copy

from .errors import (ConcurrencyError, EventStoreError, StreamDeletedError,
                     StreamNotFoundError, UpcastError)
from .events import EventData, RecordedEvent
from .upcasting import Upcasters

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

    def __init__(self, upcasters=None):
        self._streams: dict[str, list[RecordedEvent]] = {}
        self._log: list[RecordedEvent] = []
        self._truncated: dict[str, int] = {}
        self._deleted: set = set()
        self._next_position = 0
        self._subscribers: list = []
        self.subscriber_errors: list = []
        self.upcasters = upcasters if upcasters is not None else Upcasters()

    def _live(self, stream_id: str) -> None:
        _check_stream_id(stream_id)
        if stream_id in self._deleted:
            raise StreamDeletedError(f"stream {stream_id!r} was deleted")

    def _existing(self, stream_id: str) -> list:
        self._live(stream_id)
        stream = self._streams.get(stream_id)
        if not stream:
            raise StreamNotFoundError(f"no stream {stream_id!r}")
        return stream

    def _check_expected(self, stream_id: str, expected_version) -> None:
        if expected_version != ANY:
            if isinstance(expected_version, bool) or not isinstance(expected_version, int) \
                    or expected_version < NO_STREAM:
                raise ValueError("expected_version must be ANY, NO_STREAM or a version >= 0")
        current = self.stream_version(stream_id)
        if expected_version != ANY and expected_version != current:
            raise ConcurrencyError(stream_id, expected_version, current)

    # -- writing -------------------------------------------------------------------------
    def append(self, stream_id: str, events, expected_version: int = ANY) -> int:
        """Append ``events`` (``EventData``) to a stream atomically; return its new version."""
        self._live(stream_id)
        events = list(events)
        for ev in events:
            if not isinstance(ev, EventData):
                raise EventStoreError("append() takes EventData objects")
            ev.validate()
            if ev.schema_version > self.upcasters.latest(ev.type):
                raise UpcastError(f"{ev.type}: unknown schema version {ev.schema_version}")
        self._check_expected(stream_id, expected_version)
        if not events:
            return self.stream_version(stream_id)
        stream = self._streams.setdefault(stream_id, [])
        recorded = []
        for ev in events:
            rec = RecordedEvent(stream_id, len(stream), self._next_position, ev.type,
                                copy.deepcopy(ev.data), copy.deepcopy(ev.metadata),
                                ev.schema_version)
            self._next_position += 1
            stream.append(rec)
            self._log.append(rec)
            recorded.append(rec)
        self._notify(recorded)
        return len(stream) - 1

    def truncate_before(self, stream_id: str, version: int) -> None:
        """Hide the stream's events with a version below ``version``."""
        stream = self._existing(stream_id)
        if isinstance(version, bool) or not isinstance(version, int) \
                or not 0 <= version <= len(stream):
            raise ValueError("version must be between 0 and stream_version + 1")
        if version > self._truncated.get(stream_id, 0):
            self._truncated[stream_id] = version

    def truncated_before(self, stream_id: str) -> int:
        self._existing(stream_id)
        return self._truncated.get(stream_id, 0)

    def delete_stream(self, stream_id: str, expected_version: int = ANY) -> None:
        """Delete the stream for good."""
        self._existing(stream_id)
        self._check_expected(stream_id, expected_version)
        self._deleted.add(stream_id)
        self._log = [ev for ev in self._log if ev.stream_id != stream_id]
        del self._streams[stream_id]
        self._truncated.pop(stream_id, None)

    # -- reading -------------------------------------------------------------------------
    def _visible(self, ev: RecordedEvent) -> bool:
        return ev.version >= self._truncated.get(ev.stream_id, 0)

    def _out(self, ev: RecordedEvent, raw: bool) -> RecordedEvent:
        ev = ev.copy()
        return ev if raw else self.upcasters.upcast(ev)

    def stream_version(self, stream_id: str) -> int:
        """The version of the stream's last event, or ``NO_STREAM`` (-1) if it has none."""
        self._live(stream_id)
        stream = self._streams.get(stream_id)
        return len(stream) - 1 if stream else NO_STREAM

    def read_stream(self, stream_id: str, from_version: int = 0, max_count=None,
                    raw: bool = False) -> list:
        """Visible events of one stream with ``version >= from_version``, oldest first."""
        self._live(stream_id)
        _check_count("from_version", from_version, 0)
        if max_count is not None:
            _check_count("max_count", max_count, 0)
        stream = self._existing(stream_id)
        start = max(from_version, self._truncated.get(stream_id, 0))
        selected = stream[start:]
        if max_count is not None:
            selected = selected[:max_count]
        return [self._out(ev, raw) for ev in selected]

    def read_all(self, from_position: int = 0, max_count=None, raw: bool = False) -> list:
        """Visible events of all streams with ``position >= from_position``."""
        _check_count("from_position", from_position, 0)
        if max_count is not None:
            _check_count("max_count", max_count, 0)
        out = []
        for ev in self._log:
            if ev.position < from_position or not self._visible(ev):
                continue
            if max_count is not None and len(out) >= max_count:
                break
            out.append(self._out(ev, raw))
        return out

    def streams(self) -> list:
        """Ids of all streams that have events, in the order they were created."""
        return list(self._streams)

    def __len__(self) -> int:
        return sum(1 for ev in self._log if self._visible(ev))

    # -- subscriptions -------------------------------------------------------------------
    def subscribe(self, callback):
        """Call ``callback(events)`` after every successful non-empty append."""
        token = [callback]
        self._subscribers.append(token)

        def unsubscribe():
            if token in self._subscribers:
                self._subscribers.remove(token)

        return unsubscribe

    def _notify(self, recorded: list) -> None:
        for token in list(self._subscribers):
            try:
                token[0]([self._out(ev, False) for ev in recorded])
            except Exception as exc:  # noqa: BLE001 - recorded for the caller to inspect
                self.subscriber_errors.append(exc)
