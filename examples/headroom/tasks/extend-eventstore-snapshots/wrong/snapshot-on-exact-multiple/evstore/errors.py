"""Exception types raised by evstore."""


class EventStoreError(Exception):
    """Base class for every error evstore raises."""


class ConcurrencyError(EventStoreError):
    """The stream's current version did not match the expected version."""

    def __init__(self, stream_id, expected, actual):
        super().__init__(f"stream {stream_id!r}: expected version {expected}, actual {actual}")
        self.stream_id = stream_id
        self.expected = expected
        self.actual = actual


class StreamNotFoundError(EventStoreError):
    """The stream has no events."""


class AggregateError(EventStoreError):
    """An aggregate could not apply an event or was used incorrectly."""


class StreamDeletedError(EventStoreError):
    """The stream was deleted."""


class StreamTruncatedError(EventStoreError):
    """The stream is truncated and no snapshot covers the hidden events."""


class UpcastError(EventStoreError):
    """An event's schema version is unknown or an upcaster returned bad data."""


class ProjectionError(EventStoreError):
    """A projection handler failed; ``position`` is the failing event's position."""

    def __init__(self, message, position):
        super().__init__(message)
        self.position = position
