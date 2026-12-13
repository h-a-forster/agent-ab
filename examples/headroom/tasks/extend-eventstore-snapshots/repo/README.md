# evstore

An in-memory event store: append-only streams with optimistic concurrency, a global log
across all streams, subscriptions, and event-sourced aggregates rebuilt by replay.

```python
from evstore import Aggregate, EventData, EventStore, NO_STREAM, Repository

store = EventStore()
store.append("cart-1", [EventData("ItemAdded", {"sku": "A", "qty": 2})], NO_STREAM)  # -> 0

class Cart(Aggregate):
    def __init__(self, aggregate_id):
        super().__init__(aggregate_id)
        self.items = {}

    def when_ItemAdded(self, data):
        self.items[data["sku"]] = self.items.get(data["sku"], 0) + data["qty"]

repo = Repository(store, Cart, "cart")
cart = repo.load("1")          # replays stream "cart-1"; cart.version == 0
cart.raise_event("ItemAdded", {"sku": "B", "qty": 1})
repo.save(cart)                # appends with expected_version=0 -> 1
```

## Modules

* `events.py`  `EventData` (what you append) and `RecordedEvent` (what you read back)
* `store.py`   `EventStore`, `ANY`, `NO_STREAM`
* `aggregate.py`  `Aggregate` base class and `Repository`
* `serialization.py`  `dumps` / `loads` (JSON Lines)
* `errors.py`  `EventStoreError` and its subclasses `ConcurrencyError`,
  `StreamNotFoundError`, `AggregateError`

## Invariants

1. **Versions.** A stream's events have versions 0, 1, 2, ... with no gaps. A stream's
   version is the version of its last event; a stream with no events has version
   `NO_STREAM` (-1) and does not exist (`read_stream` raises `StreamNotFoundError`).
2. **Positions.** Every stored event also gets a global position, 0, 1, 2, ... across all
   streams, in append order. A position is never reused.
3. **Atomic appends.** `append` validates every event (JSON-only data) and the expected
   version before storing anything: either all events of the call are stored, contiguously
   in both the stream and the global log, or none is.
4. **Optimistic concurrency.** `expected_version` is `ANY` (-2), `NO_STREAM` (-1) or the
   stream's current version; anything else raises `ConcurrencyError` (with `.expected` and
   `.actual`). `Repository.save` expects the version the aggregate was loaded at.
5. **Isolation.** The store deep-copies data on the way in and out: mutating a returned
   event's `data` or `metadata`, or the dict you appended, never changes what is stored.
6. **Subscriptions.** Subscribers are called after an append has completed, with copies
   of the stored events; their exceptions are collected in `subscriber_errors`.
7. **Replay.** An aggregate's state is a function of the events applied to it, in version
   order; `Aggregate.apply` rejects an event whose version is not the next one.

Run the tests with `python -m unittest discover -s tests -t .`.
