import json
import unittest

from evstore import (ANY, NO_STREAM, Aggregate, CheckpointStore, ConcurrencyError, EventData,
                     EventStore, EventStoreError, Projection, ProjectionError, ProjectionRunner,
                     Repository, Snapshot, SnapshotStore, StreamDeletedError,
                     StreamNotFoundError, StreamTruncatedError, UpcastError, Upcasters, dumps,
                     loads)


def ev(t, **data):
    return EventData(t, data)


class Cart(Aggregate):
    def __init__(self, aggregate_id):
        super().__init__(aggregate_id)
        self.items = {}
        self.replayed = 0

    def when_ItemAdded(self, data):
        self.items[data["sku"]] = self.items.get(data["sku"], 0) + data["qty"]
        self.replayed += 1

    def when_ItemRemoved(self, data):
        self.items.pop(data["sku"], None)
        self.replayed += 1

    def snapshot_state(self):
        return {"items": self.items}

    def restore_snapshot(self, state):
        self.items = state["items"]


def add(cart, sku, qty=1):
    cart.raise_event("ItemAdded", {"sku": sku, "qty": qty})


class ExistingBehaviour(unittest.TestCase):
    def test_append_and_read(self):
        s = EventStore()
        self.assertEqual(s.append("a", [ev("X", n=1), ev("X", n=2)], NO_STREAM), 1)
        self.assertEqual(s.append("b", [ev("Y")]), 0)
        self.assertEqual([e.version for e in s.read_stream("a")], [0, 1])
        self.assertEqual([(e.stream_id, e.position) for e in s.read_all()],
                         [("a", 0), ("a", 1), ("b", 2)])
        self.assertEqual(s.read_stream("a", from_version=1)[0].data, {"n": 2})
        self.assertEqual(s.append("c", []), NO_STREAM)
        self.assertEqual(s.streams(), ["a", "b"])
        self.assertEqual(len(s), 3)

    def test_concurrency(self):
        s = EventStore()
        s.append("a", [ev("X")])
        with self.assertRaises(ConcurrencyError):
            s.append("a", [ev("X")], NO_STREAM)
        with self.assertRaises(ConcurrencyError) as cm:
            s.append("a", [ev("X")], 5)
        self.assertEqual((cm.exception.expected, cm.exception.actual), (5, 0))
        self.assertEqual(s.append("a", [ev("X")], 0), 1)
        self.assertEqual(s.append("a", [ev("X")], ANY), 2)

    def test_atomic_and_isolation(self):
        s = EventStore()
        with self.assertRaises(EventStoreError):
            s.append("a", [ev("X"), EventData("Y", {"bad": object()})])
        self.assertEqual(s.stream_version("a"), NO_STREAM)
        with self.assertRaises(StreamNotFoundError):
            s.read_stream("a")
        payload = {"k": [1]}
        s.append("a", [EventData("X", payload)])
        payload["k"].append(2)
        got = s.read_stream("a")[0]
        got.data["k"].append(3)
        self.assertEqual(s.read_stream("a")[0].data, {"k": [1]})

    def test_subscribers(self):
        s = EventStore()
        seen = []
        unsub = s.subscribe(lambda evs: seen.append([e.position for e in evs]))
        s.subscribe(lambda evs: 1 / 0)
        s.append("a", [ev("X"), ev("X")])
        unsub()
        s.append("a", [ev("X")])
        self.assertEqual(seen, [[0, 1]])
        self.assertEqual(len(s.subscriber_errors), 2)

    def test_repository(self):
        s = EventStore()
        repo = Repository(s, Cart, "cart")
        c = Cart("1")
        add(c, "A", 2)
        self.assertEqual(repo.save(c), 0)
        self.assertEqual(c.pending_events, [])
        a, b = repo.load("1"), repo.load("1")
        self.assertEqual((a.items, a.version), ({"A": 2}, 0))
        add(a, "B")
        b.raise_event("ItemRemoved", {"sku": "A"})
        repo.save(a)
        with self.assertRaises(ConcurrencyError):
            repo.save(b)
        with self.assertRaises(StreamNotFoundError):
            repo.load("nope")

    def test_serialization(self):
        s = EventStore()
        s.append("a", [ev("X", n=1)])
        s.append("b", [ev("Y", k="v")])
        t = loads(dumps(s))
        self.assertEqual([(e.stream_id, e.type, e.data) for e in t.read_all()],
                         [("a", "X", {"n": 1}), ("b", "Y", {"k": "v"})])
        with self.assertRaises(EventStoreError):
            loads('{"stream": "a"}\n')


def upcasters():
    u = Upcasters()
    # v1 {"name": "x"} -> v2 {"title": "x"} -> v3 {"title": "x", "tags": []}
    def one(d):
        d["title"] = d.pop("name")
        return d
    u.register("Renamed", 1, one)
    u.register("Renamed", 2, lambda d: dict(d, tags=[]))
    return u


class Upcasting(unittest.TestCase):
    def test_register_order(self):
        u = Upcasters()
        with self.assertRaises(ValueError):
            u.register("X", 2, lambda d: d)
        u.register("X", 1, lambda d: d)
        with self.assertRaises(ValueError):
            u.register("X", 1, lambda d: d)
        with self.assertRaises(ValueError):
            u.register("X", 3, lambda d: d)
        u.register("X", 2, lambda d: d)
        self.assertEqual(u.latest("X"), 3)
        self.assertEqual(u.latest("Y"), 1)

    def test_schema_version_validation(self):
        s = EventStore(upcasters())
        for bad in (0, -1, True, "1", 1.0):
            with self.subTest(bad=bad):
                with self.assertRaises(EventStoreError):
                    s.append("a", [EventData("Renamed", {"name": "x"}, {}, bad)])
        with self.assertRaises(UpcastError):
            s.append("a", [EventData("Renamed", {"title": "x"}, {}, 1),
                           EventData("Renamed", {"title": "x"}, {}, 4)])
        with self.assertRaises(UpcastError):
            s.append("a", [EventData("Other", {}, {}, 2)])
        with self.assertRaises(UpcastError):
            EventStore().append("a", [EventData("Renamed", {}, {}, 2)])
        self.assertEqual(s.stream_version("a"), NO_STREAM)
        self.assertEqual(len(s), 0)
        self.assertTrue(issubclass(UpcastError, EventStoreError))

    def test_read_upcasts(self):
        s = EventStore(upcasters())
        s.append("a", [EventData("Renamed", {"name": "x"}, {"m": 1}),
                       EventData("Renamed", {"title": "y"}, {}, 2),
                       EventData("Renamed", {"title": "z", "tags": ["t"]}, {}, 3),
                       EventData("Other", {"name": "keep"})])
        got = s.read_stream("a")
        self.assertEqual([e.data for e in got], [
            {"title": "x", "tags": []}, {"title": "y", "tags": []},
            {"title": "z", "tags": ["t"]}, {"name": "keep"}])
        self.assertEqual([e.schema_version for e in got], [3, 3, 3, 1])
        self.assertEqual([(e.type, e.version, e.position) for e in got],
                         [("Renamed", 0, 0), ("Renamed", 1, 1), ("Renamed", 2, 2), ("Other", 3, 3)])
        self.assertEqual(got[0].metadata, {"m": 1})
        self.assertEqual([e.data for e in s.read_all()], [e.data for e in got])
        raw = s.read_stream("a", raw=True)
        self.assertEqual(raw[0].data, {"name": "x"})
        self.assertEqual([e.schema_version for e in raw], [1, 2, 3, 1])
        self.assertEqual(s.read_all(raw=True)[0].data, {"name": "x"})
        # The first step mutates its argument: reading again must give the same answer.
        self.assertEqual(s.read_stream("a")[0].data, {"title": "x", "tags": []})

    def test_bad_upcaster_output(self):
        u = Upcasters()
        u.register("X", 1, lambda d: [d])
        u.register("Y", 1, lambda d: {"s": {1, 2}})
        s = EventStore(u)
        s.append("a", [EventData("X", {})])
        s.append("b", [EventData("Y", {})])
        with self.assertRaises(UpcastError):
            s.read_stream("a")
        with self.assertRaises(UpcastError):
            s.read_stream("b")
        self.assertEqual(s.read_stream("a", raw=True)[0].data, {})

    def test_subscribers_and_aggregates_see_upcast(self):
        u = Upcasters()
        u.register("ItemAdded", 1, lambda d: {"sku": d["item"], "qty": d["n"]})
        s = EventStore(u)
        seen = []
        s.subscribe(lambda evs: seen.extend((e.data, e.schema_version) for e in evs))
        s.append("cart-1", [EventData("ItemAdded", {"item": "A", "n": 3})])
        s.append("cart-1", [EventData("ItemAdded", {"sku": "A", "qty": 1}, {}, 2)])
        self.assertEqual(seen, [({"sku": "A", "qty": 3}, 2), ({"sku": "A", "qty": 1}, 2)])
        self.assertEqual(Repository(s, Cart, "cart").load("1").items, {"A": 4})

    def test_serialization(self):
        s = EventStore(upcasters())
        s.append("a", [EventData("Renamed", {"name": "x"})])
        s.append("a", [EventData("Renamed", {"title": "y"}, {}, 2)])
        text = dumps(s)
        lines = [json.loads(line) for line in text.splitlines()]
        self.assertEqual([line["schema_version"] for line in lines], [1, 2])
        self.assertEqual(lines[0]["data"], {"name": "x"})
        t = loads(text, upcasters())
        self.assertEqual([e.data["title"] for e in t.read_all()], ["x", "y"])
        self.assertEqual([e.schema_version for e in t.read_all(raw=True)], [1, 2])
        old = json.dumps({"stream": "a", "version": 0, "position": 0, "type": "Renamed",
                          "data": {"name": "q"}, "metadata": {}}) + "\r\n"
        t2 = loads(old, upcasters())
        self.assertEqual(t2.read_stream("a")[0].data, {"title": "q", "tags": []})
        self.assertEqual(loads(old).read_stream("a")[0].schema_version, 1)


def five(s, stream="s"):
    s.append(stream, [ev("X", i=i) for i in range(5)])


class Truncation(unittest.TestCase):
    def test_truncate_hides(self):
        s = EventStore()
        s.append("o", [ev("O")])
        five(s)
        s.append("o", [ev("O")])
        s.truncate_before("s", 2)
        self.assertEqual([e.version for e in s.read_stream("s")], [2, 3, 4])
        self.assertEqual([e.version for e in s.read_stream("s", from_version=0)], [2, 3, 4])
        self.assertEqual([e.version for e in s.read_stream("s", from_version=3)], [3, 4])
        self.assertEqual([e.version for e in s.read_stream("s", max_count=2)], [2, 3])
        self.assertEqual([e.position for e in s.read_all()], [0, 3, 4, 5, 6])
        self.assertEqual([e.position for e in s.read_all(from_position=1, max_count=2)], [3, 4])
        self.assertEqual(len(s), 5)
        self.assertEqual(s.stream_version("s"), 4)
        self.assertEqual(s.truncated_before("s"), 2)
        self.assertEqual(s.truncated_before("o"), 0)
        with self.assertRaises(ConcurrencyError):
            s.append("s", [ev("X")], 1)
        self.assertEqual(s.append("s", [ev("X")], 4), 5)
        self.assertEqual(s.read_stream("s")[-1].position, 7)

    def test_only_forward_and_bounds(self):
        s = EventStore()
        five(s)
        s.truncate_before("s", 3)
        s.truncate_before("s", 1)
        s.truncate_before("s", 3)
        self.assertEqual(s.truncated_before("s"), 3)
        for bad in (-1, 6, 2.0):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    s.truncate_before("s", bad)
        s.truncate_before("s", 5)
        self.assertEqual(s.read_stream("s"), [])
        self.assertEqual(s.stream_version("s"), 4)
        self.assertEqual(s.streams(), ["s"])
        self.assertEqual(s.read_all(), [])
        self.assertEqual(s.append("s", [ev("X")], 4), 5)
        self.assertEqual([e.version for e in s.read_stream("s")], [5])

    def test_unknown_stream(self):
        s = EventStore()
        with self.assertRaises(StreamNotFoundError):
            s.truncate_before("nope", -5)
        with self.assertRaises(StreamNotFoundError):
            s.truncated_before("nope")


class Deletion(unittest.TestCase):
    def test_delete(self):
        s = EventStore()
        s.append("a", [ev("A")])
        five(s)
        s.append("a", [ev("A")])
        with self.assertRaises(ConcurrencyError):
            s.delete_stream("s", 3)
        self.assertEqual(len(s.read_stream("s")), 5)
        s.delete_stream("s", 4)
        self.assertEqual(s.streams(), ["a"])
        self.assertEqual([e.position for e in s.read_all()], [0, 6])
        self.assertEqual(len(s), 2)
        ops = [lambda: s.read_stream("s"), lambda: s.append("s", [ev("X")]),
               lambda: s.append("s", [ev("X")], NO_STREAM), lambda: s.append("s", []),
               lambda: s.stream_version("s"), lambda: s.truncate_before("s", 0),
               lambda: s.truncated_before("s"), lambda: s.delete_stream("s"),
               lambda: s.delete_stream("s", 99), lambda: s.truncate_before("s", -1)]
        for i, op in enumerate(ops):
            with self.subTest(i=i):
                with self.assertRaises(StreamDeletedError):
                    op()

    def test_positions_not_reused(self):
        s = EventStore()
        s.append("a", [ev("A")])
        five(s)
        s.delete_stream("s")
        s.append("b", [ev("B")])
        self.assertEqual([e.position for e in s.read_all()], [0, 6])

    def test_unknown(self):
        s = EventStore()
        with self.assertRaises(StreamNotFoundError):
            s.delete_stream("nope")
        with self.assertRaises(StreamNotFoundError):
            s.delete_stream("nope", 7)


class Snapshots(unittest.TestCase):
    def setUp(self):
        self.store = EventStore()
        self.snaps = SnapshotStore()
        self.repo = Repository(self.store, Cart, "cart", snapshots=self.snaps, snapshot_every=3)

    def save_n(self, cart, n):
        for i in range(n):
            add(cart, f"k{i % 2}")
        return self.repo.save(cart)

    def test_repository_arguments(self):
        with self.assertRaises(ValueError):
            Repository(self.store, Cart, "cart", snapshot_every=3)
        with self.assertRaises(ValueError):
            Repository(self.store, Cart, "cart", snapshots=self.snaps, snapshot_every=0)

    def test_when_written(self):
        c = Cart("1")
        self.save_n(c, 2)                     # v1: 2 events
        self.assertIsNone(self.snaps.get("cart-1"))
        self.save_n(c, 1)                     # v2: 3 events
        snap = self.snaps.get("cart-1")
        self.assertEqual((snap.version, snap.aggregate_type, snap.schema), (2, "Cart", 1))
        self.assertEqual(snap.stream_id, "cart-1")
        self.assertEqual(snap.state, {"items": {"k0": 2, "k1": 1}})
        self.save_n(c, 4)                     # v6: 7 events, crossed 6
        self.assertEqual(self.snaps.get("cart-1").version, 6)
        self.save_n(c, 1)                     # v7: 8 events
        self.assertEqual(self.snaps.get("cart-1").version, 6)
        self.save_n(c, 1)                     # v8: 9 events
        self.assertEqual(self.snaps.get("cart-1").version, 8)
        self.repo.save(c)                     # nothing pending
        self.assertEqual(self.snaps.get("cart-1").version, 8)

    def test_snapshot_every_one(self):
        repo = Repository(self.store, Cart, "c", snapshots=self.snaps, snapshot_every=1)
        c = Cart("x")
        add(c, "A")
        add(c, "B")
        repo.save(c)
        self.assertEqual(self.snaps.get("c-x").version, 1)

    def test_load_uses_snapshot(self):
        c = Cart("1")
        self.save_n(c, 7)                     # snapshot at 6
        add(c, "z", 5)
        self.repo.save(c)                     # v7
        loaded = self.repo.load("1")
        self.assertEqual(loaded.items, {"k0": 4, "k1": 3, "z": 5})
        self.assertEqual(loaded.version, 7)
        self.assertEqual(loaded.replayed, 1)
        plain = Repository(self.store, Cart, "cart").load("1")
        self.assertEqual(plain.items, loaded.items)
        self.assertEqual(plain.replayed, 8)

    def test_isolation(self):
        c = Cart("1")
        self.save_n(c, 3)
        c.items["k0"] = 100
        got = self.snaps.get("cart-1")
        self.assertEqual(got.state, {"items": {"k0": 2, "k1": 1}})
        got.state["items"]["k0"] = 50
        loaded = self.repo.load("1")
        self.assertEqual(loaded.items, {"k0": 2, "k1": 1})
        loaded.items["k0"] = 7
        self.assertEqual(self.repo.load("1").items, {"k0": 2, "k1": 1})

    def test_failed_save_writes_none(self):
        c = Cart("1")
        self.save_n(c, 2)
        other = self.repo.load("1")
        add(other, "q")
        self.repo.save(other)                 # v2, snapshot at 2
        self.snaps.delete("cart-1")
        add(c, "w")
        add(c, "w")
        with self.assertRaises(ConcurrencyError):
            self.repo.save(c)
        self.assertIsNone(self.snaps.get("cart-1"))

    def test_unusable_snapshots_ignored(self):
        c = Cart("1")
        self.save_n(c, 4)                     # v3, snapshot at 3
        state = {"items": {"bogus": 1}}
        for snap in [Snapshot("cart-1", 2, "Other", 1, state),
                     Snapshot("cart-1", 2, "Cart", 2, state),
                     Snapshot("cart-1", 9, "Cart", 1, state)]:
            with self.subTest(snap=snap):
                self.snaps.save(snap)
                loaded = self.repo.load("1")
                self.assertEqual(loaded.items, {"k0": 2, "k1": 2})
                self.assertEqual(loaded.replayed, 4)
        self.snaps.save(Snapshot("cart-1", 3, "Cart", 1, state))
        self.assertEqual(self.repo.load("1").items, {"bogus": 1})

    def test_schema_bump(self):
        class Cart2(Cart):
            SNAPSHOT_SCHEMA = 2
        Cart2.__name__ = "Cart"
        c = Cart("1")
        self.save_n(c, 3)
        repo2 = Repository(self.store, Cart2, "cart", snapshots=self.snaps)
        self.assertEqual(repo2.load("1").replayed, 3)
        self.assertEqual(self.repo.load("1").replayed, 0)

    def test_read_only_snapshots(self):
        repo = Repository(self.store, Cart, "cart", snapshots=self.snaps)
        c = Cart("1")
        for _ in range(5):
            add(c, "A")
        repo.save(c)
        self.assertIsNone(self.snaps.get("cart-1"))
        self.snaps.save(Snapshot("cart-1", 3, "Cart", 1, {"items": {"A": 4}}))
        loaded = repo.load("1")
        self.assertEqual((loaded.items, loaded.replayed, loaded.version), ({"A": 5}, 1, 4))

    def test_base_methods(self):
        a = Aggregate("x")
        self.assertEqual(Aggregate.SNAPSHOT_SCHEMA, 1)
        with self.assertRaises(NotImplementedError):
            a.snapshot_state()
        with self.assertRaises(NotImplementedError):
            a.restore_snapshot({})

    def test_truncated_streams(self):
        c = Cart("1")
        self.save_n(c, 3)                     # v2, snapshot at 2
        self.save_n(c, 2)                     # v4
        self.assertEqual(self.snaps.get("cart-1").version, 2)
        self.store.truncate_before("cart-1", 3)
        loaded = self.repo.load("1")
        self.assertEqual((loaded.items, loaded.replayed), ({"k0": 3, "k1": 2}, 2))
        self.store.truncate_before("cart-1", 4)
        with self.assertRaises(StreamTruncatedError):
            self.repo.load("1")
        with self.assertRaises(StreamTruncatedError):
            Repository(self.store, Cart, "cart").load("1")
        self.snaps.save(Snapshot("cart-1", 4, "Cart", 1, {"items": {"s": 1}}))
        self.store.truncate_before("cart-1", 5)
        loaded = self.repo.load("1")
        self.assertEqual((loaded.items, loaded.replayed, loaded.version), ({"s": 1}, 0, 4))
        self.snaps.save(Snapshot("cart-1", 4, "Cart", 9, {"items": {"s": 1}}))
        with self.assertRaises(StreamTruncatedError):
            self.repo.load("1")

    def test_deleted_and_missing(self):
        c = Cart("1")
        self.save_n(c, 3)
        self.store.delete_stream("cart-1")
        with self.assertRaises(StreamDeletedError):
            self.repo.load("1")
        with self.assertRaises(StreamNotFoundError):
            self.repo.load("2")


class Recorder(Projection):
    def __init__(self, fail_on=None):
        super().__init__()
        self.seen = []
        self.fail_on = fail_on

    def when_X(self, event):
        if self.fail_on is not None and event.data.get("i") == self.fail_on:
            raise KeyError("boom")
        self.seen.append((event.stream_id, event.data.get("i")))

    def when_Y(self, event):
        self.seen.append(("Y", event.position))


class OnlyY(Recorder):
    event_types = {"Y"}


class Projections(unittest.TestCase):
    def setUp(self):
        self.s = EventStore()
        self.cp = CheckpointStore()

    def test_catch_up(self):
        five(self.s)
        p = Recorder()
        r = ProjectionRunner(self.s, p, self.cp, "rec")
        self.assertEqual(r.checkpoint, -1)
        self.assertEqual(self.cp.get("other"), -1)
        self.assertEqual(r.catch_up(), 5)
        self.assertEqual(r.checkpoint, 4)
        self.assertEqual(self.cp.get("rec"), 4)
        self.assertEqual(r.catch_up(), 0)
        self.s.append("t", [ev("X", i=9), ev("Z")])
        self.assertEqual(r.catch_up(), 2)
        self.assertEqual(r.checkpoint, 6)
        self.assertEqual(p.seen[-1], ("t", 9))
        r2 = ProjectionRunner(self.s, Recorder(), self.cp, "rec")
        self.assertEqual(r2.catch_up(), 0)
        r3 = ProjectionRunner(self.s, Recorder(), self.cp, "fresh")
        self.assertEqual(r3.catch_up(), 7)

    def test_filter_and_max_events(self):
        self.s.append("a", [ev("X", i=0), ev("Y"), ev("X", i=1), ev("X", i=2), ev("Y")])
        p = OnlyY()
        r = ProjectionRunner(self.s, p, self.cp, "y")
        self.assertEqual(r.catch_up(max_events=0), 0)
        self.assertEqual(r.checkpoint, -1)
        self.assertEqual(r.catch_up(max_events=3), 1)
        self.assertEqual(r.checkpoint, 2)
        self.assertEqual(r.catch_up(max_events=1), 0)
        self.assertEqual(r.checkpoint, 3)
        self.assertEqual(r.catch_up(), 1)
        self.assertEqual(r.checkpoint, 4)
        self.assertEqual(p.seen, [("Y", 1), ("Y", 4)])
        for bad in (-1, 1.5):
            with self.assertRaises(ValueError):
                r.catch_up(max_events=bad)

    def test_failure_and_retry(self):
        five(self.s)
        p = Recorder(fail_on=3)
        r = ProjectionRunner(self.s, p, self.cp, "f")
        with self.assertRaises(ProjectionError) as cm:
            r.catch_up()
        self.assertEqual(cm.exception.position, 3)
        self.assertIsInstance(cm.exception.__cause__, KeyError)
        self.assertEqual(r.checkpoint, 2)
        self.assertEqual(p.seen, [("s", 0), ("s", 1), ("s", 2)])
        with self.assertRaises(ProjectionError):
            r.catch_up()
        p.fail_on = None
        self.assertEqual(r.catch_up(), 2)
        self.assertEqual([i for _, i in p.seen], [0, 1, 2, 3, 4])

    def test_hidden_events_and_upcasting(self):
        u = Upcasters()
        u.register("X", 1, lambda d: dict(d, up=True))
        s = EventStore(u)
        five(s, "a")
        five(s, "b")
        s.append("c", [ev("X", i=7)])
        s.delete_stream("a")
        s.truncate_before("b", 3)
        got = []

        class P(Projection):
            def when_X(self, event):
                got.append((event.stream_id, event.data["i"], event.data.get("up"),
                            event.position))

        r = ProjectionRunner(s, P(), self.cp, "p")
        self.assertEqual(r.catch_up(max_events=2), 2)
        self.assertEqual(r.checkpoint, 9)
        self.assertEqual(r.catch_up(), 1)
        self.assertEqual(got, [("b", 3, True, 8), ("b", 4, True, 9), ("c", 7, True, 10)])
        self.assertEqual(r.checkpoint, 10)

    def test_follow(self):
        self.s.append("a", [ev("X", i=0)])
        p = Recorder()
        r = ProjectionRunner(self.s, p, self.cp, "live")
        r.follow()
        self.assertEqual(p.seen, [("a", 0)])
        r.follow()
        self.s.append("a", [ev("X", i=1), ev("X", i=2)])
        self.assertEqual(p.seen, [("a", 0), ("a", 1), ("a", 2)])
        self.assertEqual(r.checkpoint, 2)
        r.stop()
        self.s.append("a", [ev("X", i=3)])
        self.assertEqual(len(p.seen), 3)
        self.assertEqual(r.checkpoint, 2)
        r.follow()
        self.assertEqual(len(p.seen), 4)
        p.fail_on = 5
        self.s.append("a", [ev("X", i=5)])
        self.assertEqual(self.s.stream_version("a"), 4)
        self.assertEqual(len(self.s.subscriber_errors), 1)
        self.assertIsInstance(self.s.subscriber_errors[0], ProjectionError)
        self.assertEqual(r.checkpoint, 3)
        p.fail_on = None
        self.s.append("a", [ev("X", i=6)])
        self.assertEqual([i for _, i in p.seen], [0, 1, 2, 3, 5, 6])
        self.assertEqual(r.checkpoint, 5)


if __name__ == "__main__":
    unittest.main()
