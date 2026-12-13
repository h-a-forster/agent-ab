"""evstore: an in-memory event store with optimistic concurrency and aggregates."""

from .aggregate import Aggregate, Repository
from .errors import AggregateError, ConcurrencyError, EventStoreError, StreamNotFoundError
from .events import EventData, RecordedEvent
from .serialization import dumps, loads
from .store import ANY, NO_STREAM, EventStore

__all__ = [
    "Aggregate", "Repository", "AggregateError", "ConcurrencyError", "EventStoreError",
    "StreamNotFoundError", "EventData", "RecordedEvent", "dumps", "loads", "ANY", "NO_STREAM",
    "EventStore",
]
