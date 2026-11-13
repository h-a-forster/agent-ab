"""Aggregate snapshots: saved state at a stream version, so loads replay fewer events."""

from __future__ import annotations

import copy
from dataclasses import dataclass


@dataclass(frozen=True)
class Snapshot:
    stream_id: str
    version: int
    aggregate_type: str
    schema: int
    state: dict


class SnapshotStore:
    """At most one snapshot per stream, deep-copied in and out."""

    def __init__(self):
        self._snaps: dict[str, Snapshot] = {}

    def _copy(self, snap: Snapshot) -> Snapshot:
        return Snapshot(snap.stream_id, snap.version, snap.aggregate_type, snap.schema,
                        copy.deepcopy(snap.state))

    def save(self, snapshot: Snapshot) -> None:
        self._snaps[snapshot.stream_id] = self._copy(snapshot)

    def get(self, stream_id: str):
        snap = self._snaps.get(stream_id)
        return None if snap is None else self._copy(snap)

    def delete(self, stream_id: str) -> None:
        self._snaps.pop(stream_id, None)
