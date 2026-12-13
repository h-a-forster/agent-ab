import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from pickplan import allocate

from checks._orig_allocate import allocate as ref_allocate

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 8.0        # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 120.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "00ef6da8841a22076e7cbcc4e71d5cea41763a76b27e9d06e7985f316021404e"


def random_case(rng, n_lots, n_events, n_skus, max_qty, horizon):
    skus = [f"s{k}" for k in range(n_skus)]
    ids = [f"L{i}" for i in range(n_lots + n_events)]
    rng.shuffle(ids)  # lot ids not in creation order
    lots = [(ids[i], rng.choice(skus), rng.randrange(0, max_qty + 1), rng.randrange(0, horizon))
            for i in range(n_lots)]
    events = []
    day = 0
    for e in range(n_events):
        day += rng.choice([0, 0, 1])
        if rng.random() < 0.25:
            events.append(("receive", ids[n_lots + e], day, rng.choice(skus),
                           rng.randrange(0, max_qty + 1), day + rng.randrange(-2, horizon)))
        else:
            events.append(("order", rng.choice([e, f"o{e}"]), day, rng.choice(skus + ["none"]),
                           rng.randrange(1, max_qty * 2 + 1), rng.choice(["all", "partial"])))
    return lots, events


class SameAsOriginal(unittest.TestCase):
    def check(self, lots, events):
        self.assertEqual(allocate(list(lots), list(events)), ref_allocate(lots, events), (lots, events))

    def test_random_small(self):
        rng = random.Random(101)
        for _ in range(2000):
            self.check(*random_case(rng, rng.randrange(0, 8), rng.randrange(0, 12), rng.randrange(1, 3),
                                    rng.randrange(1, 5), rng.randrange(1, 6)))

    def test_random_medium(self):
        rng = random.Random(102)
        for _ in range(80):
            self.check(*random_case(rng, rng.randrange(20, 200), rng.randrange(50, 300),
                                    rng.randrange(1, 6), rng.randrange(1, 20), rng.randrange(2, 30)))

    def test_smallest_remaining_after_partial_pick(self):
        lots = [("b", "x", 2, 9), ("a", "x", 3, 9), ("c", "x", 1, 10)]
        events = [("order", 1, 0, "x", 1, "partial"), ("order", 2, 0, "x", 2, "partial"),
                  ("order", 3, 0, "x", 3, "partial")]
        self.assertEqual(allocate(lots, events)[0],
                         [(1, [("b", 1)], 0), (2, [("b", 1), ("a", 1)], 0),
                          (3, [("a", 2), ("c", 1)], 0)])
        lots = [("a", "x", 3, 9), ("b", "x", 3, 9)]
        events = [("order", 1, 0, "x", 1, "partial"), ("order", 2, 0, "x", 4, "partial")]
        self.assertEqual(allocate(lots, events)[0],
                         [(1, [("a", 1)], 0), (2, [("a", 2), ("b", 2)], 0)])

    def test_expiry_day_not_usable(self):
        lots = [("a", "x", 5, 3), ("b", "x", 5, 4)]
        events = [("order", 1, 3, "x", 6, "partial"), ("order", 2, 4, "x", 1, "partial")]
        self.assertEqual(allocate(lots, events),
                         ([(1, [("b", 5)], 1), (2, [], 1)], [("a", 5), ("b", 0)]))

    def test_all_mode(self):
        lots = [("a", "x", 2, 10), ("b", "x", 3, 10), ("c", "y", 9, 10)]
        events = [("order", 1, 0, "x", 6, "all"), ("order", 2, 0, "x", 5, "all"),
                  ("order", 3, 0, "x", 1, "all"), ("order", 4, 0, "z", 1, "all")]
        self.assertEqual(allocate(lots, events)[0],
                         [(1, [], 6), (2, [("a", 2), ("b", 3)], 0), (3, [], 1), (4, [], 1)])

    def test_lot_id_string_order(self):
        lots = [("L10", "x", 1, 5), ("L9", "x", 1, 5), ("L1", "x", 1, 5)]
        self.assertEqual(allocate(lots, [("order", 1, 0, "x", 3, "partial")])[0],
                         [(1, [("L1", 1), ("L10", 1), ("L9", 1)], 0)])

    def test_received_expired_and_empty_lots(self):
        events = [("receive", "r1", 5, "x", 4, 5), ("receive", "r2", 5, "x", 0, 9),
                  ("receive", "r3", 5, "x", 2, 6), ("order", 1, 5, "x", 3, "partial"),
                  ("order", 2, 6, "x", 1, "partial")]
        self.assertEqual(allocate([], events), ref_allocate([], events))

    def test_validation_before_allocation(self):
        good = [("a", "x", 1, 5)]
        cases = [
            ([("a", "x", 1, 5), ("a", "y", 1, 5)], []),
            ([(1, "x", 1, 5)], []),
            ([("a", "x", -1, 5)], []),
            ([("a", "x", True, 5)], []),
            ([("a", "x", 1, 5.0)], []),
            (good, [("receive", "a", 0, "x", 1, 5)]),
            (good, [("order", 1, 0, "x", 0, "all")]),
            (good, [("order", 1, 0, "x", True, "all")]),
            (good, [("order", 1, 0, "x", 1, "some")]),
            (good, [("order", 1, 1, "x", 1, "all"), ("order", 2, 0, "x", 1, "all")]),
            (good, [("order", 1, True, "x", 1, "all")]),
            (good, [("cancel", 1, 0)]),
            (good, [("order", 1, 0, "x", 1, "all"), ("receive", "b", 0, "x", 1, 2.5)]),
        ]
        for lots, events in cases:
            with self.assertRaises(ValueError):
                allocate(lots, events)

    def test_iterables(self):
        lots, events = random_case(random.Random(103), 10, 20, 2, 5, 6)
        self.assertEqual(allocate(iter(lots), iter(events)), ref_allocate(lots, events))


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from pickplan import allocate

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = allocate(*args)
    elapsed = time.perf_counter() - t0
    faulthandler.cancel_dump_traceback_later()
    digest = hashlib.sha256(json.dumps(out, sort_keys=True, default=repr).encode()).hexdigest()
    print(json.dumps({"elapsed": elapsed, "digest": digest}), flush=True)
    """
).replace("WATCHDOG_S", repr(WATCHDOG_S))


class Performance(unittest.TestCase):
    def test_large_input(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(WORKSPACE) + os.pathsep + env.get("PYTHONPATH", "")
        try:
            proc = subprocess.run([sys.executable, "-c", PERF_SCRIPT], cwd=WORKSPACE, env=env,
                                  capture_output=True, text=True, timeout=PROCESS_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            self.fail(f"timed out after {PROCESS_TIMEOUT_S}s")
        if proc.returncode != 0:
            self.fail(f"did not finish within {WATCHDOG_S}s or crashed "
                      f"(exit {proc.returncode}): {proc.stderr.strip()[-800:]}")
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(result["digest"], EXPECTED_DIGEST, "large-input output differs")
        self.assertLess(result["elapsed"], TIME_LIMIT_S, f"took {result['elapsed']:.2f}s")


if __name__ == "__main__":
    unittest.main()
