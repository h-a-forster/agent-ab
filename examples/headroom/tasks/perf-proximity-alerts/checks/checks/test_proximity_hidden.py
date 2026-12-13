import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from geoping import match_pings

from checks._orig_match import match_pings as ref_match

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 15.0       # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 90.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "bb53c9fb40ae10134221db810ce1aebaa49b0bcf2f58aad4a7ca1b6ce638074b"


def random_pings(rng, n, span, devices, dt):
    t = rng.randrange(-5, 5)
    out = []
    for i in range(n):
        t += rng.randrange(0, dt + 1)
        out.append((i if rng.random() < 0.5 else f"p{i}", rng.randrange(devices), t,
                    rng.randrange(-span, span + 1), rng.randrange(-span, span + 1)))
    return out


class SameAsOriginal(unittest.TestCase):
    def check(self, pings, radius, window):
        self.assertEqual(match_pings(list(pings), radius, window), ref_match(pings, radius, window),
                         (pings, radius, window))

    def test_random_small(self):
        rng = random.Random(11)
        for _ in range(1500):
            pings = random_pings(rng, rng.randrange(0, 30), rng.randrange(0, 12),
                                 rng.randrange(1, 5), rng.randrange(0, 3))
            self.check(pings, rng.randrange(0, 8), rng.randrange(0, 6))

    def test_random_medium(self):
        rng = random.Random(12)
        for _ in range(60):
            pings = random_pings(rng, rng.randrange(100, 500), rng.randrange(5, 200),
                                 rng.randrange(2, 30), rng.randrange(0, 4))
            self.check(pings, rng.randrange(0, 60), rng.randrange(0, 50))

    def test_dense_ties(self):
        # Many pings on a few lattice points: equal distances and equal times everywhere.
        rng = random.Random(13)
        for _ in range(400):
            pings = random_pings(rng, rng.randrange(2, 40), 2, rng.randrange(2, 4), 1)
            self.check(pings, rng.choice([0, 1, 2, 3]), rng.choice([0, 1, 2, 100]))

    def test_large_radius_and_window(self):
        rng = random.Random(14)
        for _ in range(100):
            pings = random_pings(rng, rng.randrange(10, 80), 20, 3, 2)
            self.check(pings, rng.choice([25, 40, 1000]), rng.choice([10, 1000]))

    def test_boundaries_inclusive(self):
        pings = [("a", 1, 0, 0, 0), ("b", 2, 10, 3, 4), ("c", 3, 11, -3, -4)]
        self.assertEqual(match_pings(pings, 5, 10), [("a", None, None), ("b", "a", 25),
                                                     ("c", None, None)])

    def test_consumed_once(self):
        pings = [("a", 1, 0, 0, 0), ("b", 2, 1, 1, 0), ("c", 3, 2, 0, 1), ("d", 4, 3, 0, 0)]
        self.assertEqual(match_pings(pings, 3, 10), ref_match(pings, 3, 10))

    def test_negative_coordinates(self):
        rng = random.Random(15)
        for _ in range(300):
            pings = [(i, rng.randrange(3), i // 2, rng.randrange(-40, -30), rng.randrange(-10, 10))
                     for i in range(rng.randrange(1, 25))]
            self.check(pings, rng.randrange(0, 6), 5)

    def test_invalid_parameters(self):
        for radius, window in [(-1, 1), (1, -1), (True, 1), (1, False), (1.0, 1), (1, "2")]:
            with self.assertRaises(ValueError):
                match_pings([("a", 1, 0, 0, 0)], radius, window)

    def test_out_of_order_raises(self):
        with self.assertRaises(ValueError):
            match_pings([("a", 1, 0, 0, 0), ("b", 2, 3, 0, 0), ("c", 3, 2, 0, 0)], 1, 1)

    def test_generator_input(self):
        pings = random_pings(random.Random(16), 50, 10, 3, 1)
        self.assertEqual(match_pings((p for p in pings), 4, 3), ref_match(pings, 4, 3))

    def test_empty(self):
        self.assertEqual(match_pings([], 0, 0), [])


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from geoping import match_pings

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = match_pings(*args)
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
