import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from counterq import simulate

from checks._orig_sim import simulate as ref_simulate

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 10.0       # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 120.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "c01a6d0e6f68ab7847c412223c975b4205dc2cc4ec9cade901fcce6cb9d88e44"


def random_customers(rng, n, horizon, max_service, max_patience):
    out = []
    for i in range(n):
        patience = None if rng.random() < 0.3 else rng.randrange(0, max_patience + 1)
        out.append((rng.choice([i, f"c{i}"]), rng.randrange(0, horizon + 1),
                    rng.randrange(1, max_service + 1), rng.randrange(-1, 3), patience))
    return out


class SameAsOriginal(unittest.TestCase):
    def check(self, customers, tellers):
        self.assertEqual(simulate(list(customers), tellers), ref_simulate(customers, tellers),
                         (customers, tellers))

    def test_random_small(self):
        rng = random.Random(91)
        for _ in range(2000):
            customers = random_customers(rng, rng.randrange(0, 15), rng.randrange(0, 8),
                                         rng.randrange(1, 5), rng.randrange(0, 5))
            self.check(customers, rng.randrange(1, 4))

    def test_random_medium(self):
        rng = random.Random(92)
        for _ in range(60):
            customers = random_customers(rng, rng.randrange(50, 250), rng.randrange(10, 300),
                                         rng.randrange(1, 30), rng.randrange(0, 40))
            self.check(customers, rng.randrange(1, 8))

    def test_everyone_at_once(self):
        rng = random.Random(93)
        for _ in range(300):
            customers = random_customers(rng, rng.randrange(1, 20), 0, 3, 3)
            self.check(customers, rng.randrange(1, 5))

    def test_freed_at_deadline_still_serves(self):
        customers = [("a", 0, 3, 0, None), ("b", 0, 1, 0, 3)]
        self.assertEqual(simulate(customers, 1), [("a", 0, 0), ("b", 0, 3)])

    def test_zero_patience(self):
        customers = [("a", 0, 3, 0, None), ("b", 1, 1, 5, 0), ("c", 3, 1, 0, 0)]
        self.assertEqual(simulate(customers, 1), [("a", 0, 0), ("b", None, 1), ("c", 0, 3)])

    def test_longest_free_teller(self):
        customers = [("a", 0, 5, 0, None), ("b", 0, 2, 0, None), ("c", 6, 1, 0, None),
                     ("d", 6, 1, 0, None), ("e", 6, 1, 0, None)]
        self.assertEqual(simulate(customers, 3), ref_simulate(customers, 3))
        self.assertEqual(simulate(customers, 3)[2:], [("c", 2, 6), ("d", 1, 6), ("e", 0, 6)])

    def test_priority_then_arrival_then_input(self):
        customers = [("busy", 0, 10, 0, None), ("p0", 1, 1, 0, None), ("late-hi", 5, 1, 1, None),
                     ("early-hi", 2, 1, 1, None), ("p0b", 1, 1, 0, None)]
        self.assertEqual(simulate(customers, 1), ref_simulate(customers, 1))

    def test_unsorted_arrivals(self):
        customers = [("z", 9, 1, 0, None), ("y", 0, 4, 0, 1), ("x", 2, 2, 0, 1), ("w", 0, 1, 0, None)]
        self.assertEqual(simulate(customers, 1), ref_simulate(customers, 1))

    def test_validation(self):
        good = ("a", 0, 1, 0, None)
        for customers, tellers in [([good], 0), ([good], True), ([good], 1.0),
                                   ([("a", -1, 1, 0, None)], 1), ([("a", 0, 0, 0, None)], 1),
                                   ([("a", 0, 1, 0.5, None)], 1), ([("a", 0, 1, 0, -1)], 1),
                                   ([("a", True, 1, 0, None)], 1), ([("a", 0, 1, 0, False)], 1),
                                   ([good, ("b", 0, 1, False, None)], 1)]:
            with self.assertRaises(ValueError):
                simulate(customers, tellers)

    def test_generator_and_empty(self):
        customers = random_customers(random.Random(94), 30, 20, 4, 4)
        self.assertEqual(simulate((c for c in customers), 2), ref_simulate(customers, 2))
        self.assertEqual(simulate([], 3), [])


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from counterq import simulate

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = simulate(*args)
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
