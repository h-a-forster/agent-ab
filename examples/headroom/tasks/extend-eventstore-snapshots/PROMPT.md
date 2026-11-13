`evstore` (read its README) is an in-memory event store with aggregates. Add event schema
upcasting, stream truncation and deletion, aggregate snapshots, and projections with
checkpoints. This touches `events.py`, `store.py`, `aggregate.py`, `serialization.py`,
`errors.py`, `__init__.py` and new modules of your choice. Every README invariant and all
existing behaviour stay as they are unless changed below, and the existing tests must keep
passing. The package must also export every new name below.

New errors, all subclasses of `EventStoreError`: `StreamDeletedError`,
`StreamTruncatedError`, `UpcastError`, `ProjectionError`.

## 1. Schema versions and upcasting

- `EventData` gains a last field `schema_version=1`; `validate()` raises `EventStoreError`
  unless it is an `int` (not `bool`) >= 1. `RecordedEvent` gains a last field
  `schema_version` (default 1).
- `Upcasters()`: `register(event_type, from_version, fn)` adds the step that turns version
  `from_version` of that event type into `from_version + 1`, where `fn(data) -> dict`.
  Steps must be registered in order: `from_version` must equal 1 plus the number of steps
  already registered for that type (so the first is 1), otherwise `ValueError`.
  `latest(event_type)` is 1 plus the number of registered steps for the type (1 if none).
- `EventStore(upcasters=None)` (None means no steps). `append` rejects, with `UpcastError`
  and without storing anything, a call containing an event whose `schema_version` is greater
  than `latest(type)`. The store always keeps events exactly as appended.
- `read_stream` and `read_all` gain a keyword `raw=False`. With `raw=True` they return
  events as stored. Otherwise each returned event is *upcast*: while a step exists for its
  type and current schema version, `data` becomes `fn(<deep copy of data>)` and
  `schema_version` goes up by one; `type`, `metadata`, `version` and `position` stay.
  If `fn` returns something that is not a dict of JSON data (as `append` requires),
  `UpcastError`. Upcasting never changes what is stored, even if `fn` mutates its argument.
- Subscribers receive events in upcast form, like `read_all()` returns them, and
  `Repository.load` replays upcast events.
- `dumps` writes events as stored (raw `data`) and adds a `schema_version` key to every line
  (the stored schema version). `loads(text,
  upcasters=None)` accepts lines with the six old keys or with those plus `schema_version`
  (missing means 1), and gives the new store those upcasters.

## 2. Truncation and deletion

- `store.truncate_before(stream_id, version)` hides the stream's events with a version below
  `version`. It changes nothing else: the stream's version, the versions and positions of the
  remaining events, the next version appended and the expected-version checks stay the same.
  `version` must be an `int` with `0 <= version <= stream_version + 1` (`ValueError`
  otherwise). Truncation only moves forward: a `version` at or below the current truncation
  point has no effect. Truncating everything leaves an existing stream (still listed by
  `streams()`) whose `read_stream` returns `[]`. `store.truncated_before(stream_id)` returns the current truncation point
  (0 if never truncated).
- `store.delete_stream(stream_id, expected_version=ANY)` deletes the stream for good. The
  expected version is checked as for `append` (`ConcurrencyError`). Afterwards
  `read_stream`, `append` (with any expected version, even an empty list), `stream_version`,
  `truncate_before`, `truncated_before` and `delete_stream` on it raise `StreamDeletedError`,
  and `streams()` no longer lists it.
- Precedence for every method that takes a stream id: a deleted stream raises
  `StreamDeletedError` before anything else; a stream that never had events raises
  `StreamNotFoundError` in `truncate_before`, `truncated_before` and `delete_stream` (as
  `read_stream` already does) before any argument or version check.
- Hidden events (truncated or of a deleted stream) are never returned by `read_stream` or
  `read_all`. `read_stream(from_version=f)` returns the visible events with version >= f;
  `read_all(from_position=p)` the visible events with position >= p; `max_count` counts
  returned events. `len(store)` is the number of visible events. Positions are never reused:
  the next appended event gets 1 + the highest position ever assigned.

## 3. Snapshots

- `Snapshot(stream_id, version, aggregate_type, schema, state)`, a frozen dataclass.
  `SnapshotStore()`: `save(snapshot)` keeps it as the stream's only snapshot (replacing any
  earlier one), `get(stream_id)` returns it or `None`, `delete(stream_id)` removes it. The
  store deep-copies `state` on `save` and on `get`.
- `Aggregate` gains a class attribute `SNAPSHOT_SCHEMA = 1` and two methods that subclasses
  override: `snapshot_state(self) -> dict` and `restore_snapshot(self, state)` (the base
  versions raise `NotImplementedError`).
- `Repository(store, aggregate_cls, prefix, snapshots=None, snapshot_every=None)`.
  `snapshot_every` must be an `int` >= 1 and requires `snapshots` (`ValueError` otherwise).
  With `snapshots` but no `snapshot_every`, loads use snapshots but saves never write them.
- **Writing.** After a `save` whose append succeeded and moved the aggregate from version
  `v0` (-1 if new) to `v1`, the repository saves a snapshot if and only if
  `(v1 + 1) // snapshot_every > (v0 + 1) // snapshot_every`, i.e. the stream's event count
  crossed a multiple of `snapshot_every`. The snapshot has `stream_id` the aggregate's stream, `version=v1`, `aggregate_type=
  type(aggregate).__name__`, `schema=type(aggregate).SNAPSHOT_SCHEMA` and `state=
  aggregate.snapshot_state()` taken after the save. A failed save or a save with nothing
  pending writes no snapshot.
- **Loading.** `load` raises `StreamDeletedError` for a deleted stream and
  `StreamNotFoundError` for a stream that never had events. Otherwise a snapshot from
  `snapshots.get(stream_id)` is *usable* if its `aggregate_type` equals the class's
  `__name__`, its `schema` equals the class's current `SNAPSHOT_SCHEMA`, and its `version`
  is at most the stream's version; unusable snapshots are ignored. With a usable snapshot,
  `load` creates `aggregate_cls(aggregate_id)`, calls `restore_snapshot` with the state, sets
  `version` to the snapshot's version and then applies only the events after it. Without
  one, it replays from version 0.
- **Truncated streams.** If the stream is truncated before `t > 0`, the events before `t`
  can no longer be replayed: `load` needs a usable snapshot with `version >= t - 1` and
  raises `StreamTruncatedError` otherwise.

## 4. Projections

- `Projection` base class: `handle(event)` calls `self.when_<event.type>(event)` with the
  `RecordedEvent` if such a method exists and otherwise does nothing. Class attribute
  `event_types = None`: `None` means all types, otherwise a collection of the type names the
  projection wants.
- `CheckpointStore()`: `get(name)` returns the stored position, or -1 if none;
  `set(name, position)` stores it.
- `ProjectionRunner(store, projection, checkpoints, name)`; `runner.checkpoint` is
  `checkpoints.get(name)`.
- `catch_up(max_events=None) -> int` reads the visible, upcast events with a position greater
  than the checkpoint, in position order. For each one it calls `projection.handle(event)`
  unless `event_types` excludes its type, then sets the checkpoint to that event's position
  (skipped events also move the checkpoint). It stops after `max_events` events have been
  read (skipped ones count; `0` reads nothing; must be an `int` >= 0, else `ValueError`),
  and returns the number of events passed to `handle`.
- If `handle` raises, the checkpoint stays at the last completed event and `catch_up` raises
  `ProjectionError` with attribute `position` (the failing event's position) and the
  original exception as `__cause__`. The next `catch_up` retries that event.
- `follow()` runs `catch_up()` and then subscribes, so that every later successful append
  runs `catch_up()` (an error then ends up in the store's `subscriber_errors`, as for any
  subscriber). Calling `follow()` while following does nothing. `stop()` unsubscribes.
