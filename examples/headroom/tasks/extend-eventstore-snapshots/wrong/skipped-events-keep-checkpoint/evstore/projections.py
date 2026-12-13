"""Projections: read models built from the global log, resumable via checkpoints."""

from __future__ import annotations

from .errors import ProjectionError


class Projection:
    """Base class: ``handle`` dispatches to ``when_<type>(event)`` if defined."""

    event_types = None

    def handle(self, event) -> None:
        handler = getattr(self, "when_" + event.type, None)
        if handler is not None:
            handler(event)


class CheckpointStore:
    def __init__(self):
        self._positions: dict[str, int] = {}

    def get(self, name: str) -> int:
        return self._positions.get(name, -1)

    def set(self, name: str, position: int) -> None:
        self._positions[name] = position


class ProjectionRunner:
    def __init__(self, store, projection, checkpoints, name: str):
        self.store = store
        self.projection = projection
        self.checkpoints = checkpoints
        self.name = name
        self._unsubscribe = None

    @property
    def checkpoint(self) -> int:
        return self.checkpoints.get(self.name)

    def catch_up(self, max_events=None) -> int:
        if max_events is not None and (isinstance(max_events, bool)
                                       or not isinstance(max_events, int) or max_events < 0):
            raise ValueError("max_events must be an int >= 0")
        if max_events == 0:
            return 0
        events = self.store.read_all(from_position=self.checkpoint + 1, max_count=max_events)
        wanted = self.projection.event_types
        handled = 0
        for event in events:
            if wanted is None or event.type in wanted:
                try:
                    self.projection.handle(event)
                except Exception as exc:
                    raise ProjectionError(
                        f"{self.name}: handler failed at position {event.position}",
                        event.position) from exc
                handled += 1
                self.checkpoints.set(self.name, event.position)
        return handled

    def follow(self) -> None:
        if self._unsubscribe is not None:
            return
        self.catch_up()
        self._unsubscribe = self.store.subscribe(lambda events: self.catch_up())

    def stop(self) -> None:
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
