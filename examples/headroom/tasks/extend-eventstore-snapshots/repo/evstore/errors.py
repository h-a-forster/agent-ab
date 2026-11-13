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
