import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from matchbook import run

from checks._orig_engine import run as ref_run

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 10.0       # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once run() takes this long
PROCESS_TIMEOUT_S = 90.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "a685f8e3f7e34561b486b2f66e8bbe44dafa1428ff07d6a1dc309c1a285f1ca3"


def random_events(rng, n, traders=3, prices=(98, 103)):
    events = []
    next_id = 0
    used = []
    for _ in range(n):
        r = rng.random()
        side = rng.choice("BS")
        if rng.random() < 0.15 and used:
            oid = rng.choice(used)  # id reuse
        else:
            next_id += 1
            oid = next_id if rng.random() < 0.5 else f"o{next_id}"
        trader = f"t{rng.randrange(traders)}"
        qty = rng.randrange(1, 8)
        price = rng.randrange(*prices)
        if rng.random() < 0.05:
            qty = rng.choice([0, -1, True, 2.0])
        if rng.random() < 0.04:
            price = rng.choice([0, -5, False, 100.0, None])
        if rng.random() < 0.02:
            side = rng.choice(["b", "X", None])
        if r < 0.45:
            events.append(("limit", oid, trader, side, price, qty))
            used.append(oid)
        elif r < 0.55:
            events.append(("ioc", oid, trader, side, price, qty))
            used.append(oid)
        elif r < 0.62:
            events.append(("market", oid, trader, side, qty))
            used.append(oid)
        elif r < 0.8:
            target = rng.choice(used) if used and rng.random() < 0.85 else f"z{rng.randrange(5)}"
            events.append(("cancel", target))
        else:
            target = rng.choice(used) if used and rng.random() < 0.85 else f"z{rng.randrange(5)}"
            new_qty = rng.randrange(0, 10)
            if rng.random() < 0.05:
                new_qty = rng.choice([-1, True, 3.0])
            events.append(("amend", target, new_qty))
    return events


class SameAsOriginal(unittest.TestCase):
    def check(self, events):
        self.assertEqual(run(list(events)), ref_run(list(events)), events)

    def test_random_small(self):
        rng = random.Random(1)
        for _ in range(1500):
            self.check(random_events(rng, rng.randrange(0, 40)))

    def test_random_medium(self):
        rng = random.Random(2)
        for _ in range(150):
            self.check(random_events(rng, rng.randrange(100, 400), traders=rng.randrange(1, 6),
                                     prices=(90, 90 + rng.randrange(1, 25))))

    def test_one_trader_all_stp(self):
        rng = random.Random(3)
        for _ in range(200):
            self.check(random_events(rng, rng.randrange(5, 60), traders=1))

    def test_single_price(self):
        rng = random.Random(4)
        for _ in range(300):
            self.check(random_events(rng, rng.randrange(5, 80), prices=(100, 101)))

    def test_amend_priority(self):
        events = [
            ("limit", 1, "a", "S", 100, 2),
            ("limit", 2, "b", "S", 100, 2),
            ("limit", 3, "c", "S", 100, 2),
            ("amend", 1, 3),   # increase: back of queue
            ("amend", 2, 1),   # reduce: keeps place
            ("amend", 3, 2),   # same: keeps place
            ("market", 4, "d", "B", 4),
        ]
        out = run(events)
        self.assertEqual(out, ref_run(events))
        trades = [r for r in out["records"] if r[0] == "trade"]
        self.assertEqual(trades, [("trade", 4, 2, 100, 1), ("trade", 4, 3, 100, 2),
                                  ("trade", 4, 1, 100, 1)])

    def test_stp_removes_resting(self):
        events = [
            ("limit", 1, "a", "S", 100, 2),
            ("limit", 2, "b", "S", 101, 2),
            ("limit", 3, "a", "B", 101, 3),
            ("cancel", 1),
            ("limit", 4, "c", "B", 100, 1),
        ]
        out = run(events)
        self.assertEqual(out, ref_run(events))

    def test_rejected_id_not_used(self):
        events = [
            ("limit", "x", "a", "S", 0, 2),
            ("limit", "x", "a", "S", 100, 2),
            ("market", "x", "b", "B", 1),
            ("ioc", "y", "b", "B", 99, 1),
            ("cancel", "y"),
            ("amend", "x", True),
            ("amend", "x", 0),
            ("cancel", "x"),
        ]
        self.assertEqual(run(events), ref_run(events))

    def test_unknown_kind_raises(self):
        with self.assertRaises(ValueError):
            run([("limit", 1, "a", "B", 10, 1), ("modify", 1, 2)])

    def test_accepts_iterator(self):
        events = random_events(random.Random(5), 50)
        self.assertEqual(run(iter(events)), ref_run(events))


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_events
    from matchbook import run

    events = make_events()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = run(events)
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
            self.fail(f"run() did not finish within {WATCHDOG_S}s or crashed "
                      f"(exit {proc.returncode}): {proc.stderr.strip()[-800:]}")
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(result["digest"], EXPECTED_DIGEST, "large-input output differs")
        self.assertLess(result["elapsed"], TIME_LIMIT_S, f"took {result['elapsed']:.2f}s")


if __name__ == "__main__":
    unittest.main()
