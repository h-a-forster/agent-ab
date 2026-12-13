"""evstore: an in-memory event store with optimistic concurrency and aggregates."""

from .aggregate import Aggregate, Repository
from .errors import (AggregateError, ConcurrencyError, EventStoreError, ProjectionError,
                     StreamDeletedError, StreamNotFoundError, StreamTruncatedError, UpcastError)
from .events import EventData, RecordedEvent
from .projections import CheckpointStore, Projection, ProjectionRunner
from .serialization import dumps, loads
from .snapshots import Snapshot, SnapshotStore
from .store import ANY, NO_STREAM, EventStore
from .upcasting import Upcasters

__all__ = [
    "Aggregate", "Repository", "AggregateError", "ConcurrencyError", "EventStoreError",
    "ProjectionError", "StreamDeletedError", "StreamNotFoundError", "StreamTruncatedError",
    "UpcastError", "EventData", "RecordedEvent", "CheckpointStore", "Projection",
    "ProjectionRunner", "dumps", "loads", "Snapshot", "SnapshotStore", "ANY", "NO_STREAM",
    "EventStore", "Upcasters",
]
