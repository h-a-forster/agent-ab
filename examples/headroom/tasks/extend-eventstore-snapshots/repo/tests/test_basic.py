import unittest

from evstore import (ANY, NO_STREAM, Aggregate, ConcurrencyError, EventData, EventStore,
                     EventStoreError, Repository, StreamNotFoundError, dumps, loads)


def ev(t, **data):
    return EventData(t, data)


class Cart(Aggregate):
    def __init__(self, aggregate_id):
        super().__init__(aggregate_id)
        self.items = {}

    def when_ItemAdded(self, data):
        self.items[data["sku"]] = self.items.get(data["sku"], 0) + data["qty"]

    def when_ItemRemoved(self, data):
        self.items.pop(data["sku"], None)


class Store(unittest.TestCase):
    def test_append_and_read(self):
        s = EventStore()
        self.assertEqual(s.append("a", [ev("X", n=1), ev("X", n=2)], NO_STREAM), 1)
        self.assertEqual(s.append("b", [ev("Y")]), 0)
        self.assertEqual([e.version for e in s.read_stream("a")], [0, 1])
        self.assertEqual([(e.stream_id, e.position) for e in s.read_all()],
                         [("a", 0), ("a", 1), ("b", 2)])
        self.assertEqual(s.read_stream("a", from_version=1)[0].data, {"n": 2})

    def test_concurrency(self):
        s = EventStore()
        s.append("a", [ev("X")])
        with self.assertRaises(ConcurrencyError):
            s.append("a", [ev("X")], NO_STREAM)
        with self.assertRaises(ConcurrencyError):
            s.append("a", [ev("X")], 5)
        self.assertEqual(s.append("a", [ev("X")], 0), 1)
        self.assertEqual(s.append("a", [ev("X")], ANY), 2)

    def test_atomic(self):
        s = EventStore()
        with self.assertRaises(EventStoreError):
            s.append("a", [ev("X"), EventData("Y", {"bad": object()})])
        self.assertEqual(s.stream_version("a"), NO_STREAM)
        with self.assertRaises(StreamNotFoundError):
            s.read_stream("a")


class Aggregates(unittest.TestCase):
    def test_round_trip(self):
        s = EventStore()
        repo = Repository(s, Cart, "cart")
        c = Cart("1")
        c.raise_event("ItemAdded", {"sku": "A", "qty": 2})
        self.assertEqual(repo.save(c), 0)
        c2 = repo.load("1")
        self.assertEqual(c2.items, {"A": 2})
        self.assertEqual(c2.version, 0)

    def test_concurrent_save(self):
        s = EventStore()
        repo = Repository(s, Cart, "cart")
        c = Cart("1")
        c.raise_event("ItemAdded", {"sku": "A", "qty": 1})
        repo.save(c)
        a, b = repo.load("1"), repo.load("1")
        a.raise_event("ItemAdded", {"sku": "B", "qty": 1})
        b.raise_event("ItemRemoved", {"sku": "A"})
        repo.save(a)
        with self.assertRaises(ConcurrencyError):
            repo.save(b)


class Serialization(unittest.TestCase):
    def test_round_trip(self):
        s = EventStore()
        s.append("a", [ev("X", n=1)])
        s.append("b", [ev("Y", k="v")])
        t = loads(dumps(s))
        self.assertEqual([(e.stream_id, e.type, e.data) for e in t.read_all()],
                         [("a", "X", {"n": 1}), ("b", "Y", {"k": "v"})])
