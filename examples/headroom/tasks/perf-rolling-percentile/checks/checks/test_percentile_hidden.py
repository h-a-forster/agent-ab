import json
import math
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from rollstat import rolling_percentiles

from checks._orig_percentile import rolling_percentiles as ref_rolling

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 30.0       # stated in the prompt
WATCHDOG_S = 60.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 150.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "e19f6701ebcc3c26061d2e993fc263eeed675b2b15f36cf38eb753dfdf963fac"


def random_samples(rng, n, dt, spread, floats=False):
    t = rng.randrange(-3, 3)
    out = []
    for _ in range(n):
        t += rng.randrange(0, dt + 1)
        r = rng.random()
        if r < 0.1:
            value = None
        elif floats and r < 0.15:
            value = math.nan
        elif floats and r < 0.5:
            value = rng.randrange(-spread, spread + 1) / 2
        else:
            value = rng.randrange(-spread, spread + 1)
        out.append((t, value))
    return out


class SameAsOriginal(unittest.TestCase):
    def check(self, samples, window, q, min_count):
        self.assertEqual(rolling_percentiles(list(samples), window, q, min_count),
                         ref_rolling(samples, window, q, min_count), (samples, window, q, min_count))

    def test_random_small(self):
        rng = random.Random(71)
        for _ in range(3000):
            samples = random_samples(rng, rng.randrange(0, 25), rng.randrange(0, 4), rng.randrange(0, 6),
                                     floats=rng.random() < 0.3)
            self.check(samples, rng.randrange(1, 8), rng.choice([0, 1, 25, 33, 50, 67, 99, 100]),
                       rng.choice([1, 1, 2, 3]))

    def test_random_medium(self):
        rng = random.Random(72)
        for _ in range(60):
            samples = random_samples(rng, rng.randrange(100, 500), rng.randrange(0, 5), 50,
                                     floats=rng.random() < 0.3)
            self.check(samples, rng.randrange(1, 60), rng.randrange(0, 101), rng.randrange(1, 10))

    def test_all_q_values(self):
        rng = random.Random(73)
        samples = random_samples(rng, 120, 1, 30)
        for q in range(101):
            self.check(samples, 25, q, 1)

    def test_window_bounds(self):
        samples = [(0, 1), (10, 2), (10, 9), (20, 3)]
        self.assertEqual(rolling_percentiles(samples, 10, 100), [1, 2, 9, 3])
        self.assertEqual(rolling_percentiles(samples, 10, 0), [1, 2, 2, 3])
        self.assertEqual(rolling_percentiles(samples, 11, 0), [1, 1, 1, 2])

    def test_same_timestamp_later_excluded(self):
        samples = [(5, 3), (5, 1), (5, 2)]
        self.assertEqual(rolling_percentiles(samples, 1, 0), [3, 1, 1])
        self.assertEqual(rolling_percentiles(samples, 1, 100), [3, 3, 3])

    def test_missing_and_nan(self):
        samples = [(0, None), (1, math.nan), (2, 4), (3, None)]
        self.assertEqual(rolling_percentiles(samples, 5, 50), [None, None, 4, 4])
        self.assertEqual(rolling_percentiles(samples, 5, 50, min_count=2), [None] * 4)

    def test_validation(self):
        good = [(0, 1)]
        for args in [(good, 0, 50), (good, True, 50), (good, 1.0, 50), (good, 5, -1), (good, 5, 101),
                     (good, 5, 50.0), (good, 5, False), (good, 5, 50, 0), (good, 5, 50, True),
                     ([(0, 1), (1.0, 2)], 5, 50), ([(True, 1)], 5, 50), ([(0, True)], 5, 50),
                     ([(0, "1")], 5, 50), ([(3, 1), (2, 1)], 5, 50)]:
            with self.assertRaises(ValueError):
                rolling_percentiles(*args)

    def test_generator_and_empty(self):
        samples = random_samples(random.Random(74), 50, 2, 9)
        self.assertEqual(rolling_percentiles((s for s in samples), 4, 50), ref_rolling(samples, 4, 50))
        self.assertEqual(rolling_percentiles([], 4, 50), [])


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from rollstat import rolling_percentiles

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = rolling_percentiles(*args)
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
