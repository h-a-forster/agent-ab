"""Saving a store as JSON Lines and loading it back."""

from __future__ import annotations

import json

from .errors import EventStoreError
from .events import EventData
from .store import NO_STREAM, EventStore

_KEYS = ("stream", "version", "position", "type", "data", "metadata")


def dumps(store: EventStore) -> str:
    """Every event in position order, one JSON object per line (``\\n``-terminated).

    Keys: ``stream``, ``version``, ``position``, ``type``, ``data``, ``metadata``, written
    with sorted keys.
    """
    lines = []
    for ev in store.read_all(raw=True):
        record = {"stream": ev.stream_id, "version": ev.version, "position": ev.position,
                  "type": ev.type, "data": ev.data, "metadata": ev.metadata,
                  "schema_version": ev.schema_version}
        lines.append(json.dumps(record, sort_keys=True) + "\n")
    return "".join(lines)


def loads(text: str, upcasters=None) -> EventStore:
    """Rebuild a store from ``dumps`` output.

    Blank lines are ignored and ``\\r\\n`` line endings are accepted. Every line must have
    exactly the keys above, positions must be 0, 1, 2, ... and each stream's versions
    0, 1, 2, ...; otherwise ``EventStoreError``.
    """
    store = EventStore(upcasters)
    expected_position = 0
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError as exc:
            raise EventStoreError(f"line {number}: invalid JSON") from exc
        if not isinstance(record, dict) or set(record) - {"schema_version"} != set(_KEYS):
            raise EventStoreError(f"line {number}: expected keys {', '.join(_KEYS)}")
        if record["position"] != expected_position:
            raise EventStoreError(f"line {number}: expected position {expected_position}")
        version = record["version"]
        if isinstance(version, bool) or not isinstance(version, int) or version < 0:
            raise EventStoreError(f"line {number}: bad version")
        expected = version - 1 if version > 0 else NO_STREAM
        try:
            store.append(record["stream"],
                         [EventData(record["type"], record["data"], record["metadata"],
                                    record.get("schema_version", 1))],
                         expected)
        except EventStoreError as exc:
            raise EventStoreError(f"line {number}: {exc}") from exc
        expected_position += 1
    return store
