import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from trendline import longest_chain

from checks._orig_chain import longest_chain as ref_chain

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 10.0       # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 120.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "fcbda1727613134261292063aa7cb2142b45a32f17e1f45e64e3137f1aceda9a"


def random_values(rng, n, spread):
    return [None if rng.random() < 0.1 else rng.randrange(-spread, spread + 1) for _ in range(n)]


class SameAsOriginal(unittest.TestCase):
    def check(self, values, max_step, min_gap):
        self.assertEqual(longest_chain(list(values), max_step, min_gap),
                         ref_chain(values, max_step, min_gap), (values, max_step, min_gap))

    def test_random_small(self):
        rng = random.Random(61)
        for _ in range(3000):
            values = random_values(rng, rng.randrange(0, 20), rng.randrange(0, 8))
            self.check(values, rng.choice([None, 0, 1, 2, 3, 5]), rng.choice([1, 1, 2, 3]))

    def test_random_medium(self):
        rng = random.Random(62)
        for _ in range(60):
            values = random_values(rng, rng.randrange(100, 600), rng.randrange(5, 100))
            self.check(values, rng.choice([None, rng.randrange(0, 30)]), rng.randrange(1, 6))

    def test_many_ties(self):
        rng = random.Random(63)
        for _ in range(800):
            values = random_values(rng, rng.randrange(5, 30), 2)
            self.check(values, rng.choice([None, 1, 2]), rng.choice([1, 2]))

    def test_latest_predecessor_and_earliest_end(self):
        self.assertEqual(longest_chain([1, 1, 2]), [1, 2])
        self.assertEqual(longest_chain([3, 2, 1]), [0])
        self.assertEqual(longest_chain([1, 5, 2, 3, 4, 0, 9]), [0, 2, 3, 4, 6])
        self.assertEqual(longest_chain([2, 1, 3, 3]), [1, 2])

    def test_min_gap_exact(self):
        self.assertEqual(longest_chain([1, 2, 3, 4], min_gap=2), [0, 2])
        self.assertEqual(longest_chain([1, 2, 3, 4], min_gap=3), [0, 3])
        self.assertEqual(longest_chain([1, 2, 3, 4], min_gap=4), [0])

    def test_max_step_inclusive(self):
        self.assertEqual(longest_chain([0, 5, 10, 16], max_step=5), [0, 1, 2])
        self.assertEqual(longest_chain([4, 4, 4], max_step=0), [0])

    def test_negative_and_none(self):
        values = [None, -5, None, -3, -4, None, -1]
        self.assertEqual(longest_chain(values), ref_chain(values))
        self.assertEqual(longest_chain([None]), [])

    def test_validation(self):
        for kwargs in [dict(max_step=-1), dict(max_step=True), dict(max_step=1.0),
                       dict(min_gap=0), dict(min_gap=True), dict(min_gap=2.0)]:
            with self.assertRaises(ValueError):
                longest_chain([1, 2], **kwargs)
        for bad in ([1, True], [1, 2.0], [1, "3"]):
            with self.assertRaises(ValueError):
                longest_chain(bad)

    def test_generator_input(self):
        values = random_values(random.Random(64), 60, 20)
        self.assertEqual(longest_chain(v for v in values), ref_chain(values))


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from trendline import longest_chain

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = longest_chain(*args)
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
