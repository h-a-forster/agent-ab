import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from loadplan import pack

from checks._orig_packing import pack as ref_pack

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 15.0       # stated in the prompt
WATCHDOG_S = 40.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 120.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "e6101e2d697f2e556c6b70776504556d01835fe29031374ce179b4724502274e"


def random_items(rng, n, capacity):
    out = []
    for i in range(n):
        size = rng.choice([0, rng.randrange(1, capacity + 1), rng.randrange(1, capacity + 3),
                           rng.randrange(1, max(2, capacity // 3))])
        out.append((rng.choice([i, f"x{i}", f"x{n - i}"]), size))
    return out


class SameAsOriginal(unittest.TestCase):
    def check(self, items, capacity, max_bins):
        self.assertEqual(pack(list(items), capacity, max_bins), ref_pack(items, capacity, max_bins),
                         (items, capacity, max_bins))

    def test_random_small(self):
        rng = random.Random(51)
        for _ in range(2000):
            capacity = rng.randrange(1, 12)
            self.check(random_items(rng, rng.randrange(0, 25), capacity), capacity,
                       rng.choice([None, None, 0, 1, 2, 3, 5]))

    def test_random_medium(self):
        rng = random.Random(52)
        for _ in range(100):
            capacity = rng.randrange(10, 200)
            self.check(random_items(rng, rng.randrange(100, 600), capacity), capacity,
                       rng.choice([None, rng.randrange(0, 100)]))

    def test_equal_sizes_keep_input_order(self):
        items = [("z", 5), ("a", 5), ("m", 5), ("b", 6)]
        self.assertEqual(pack(items, 11)["bins"], [["b", "z"], ["a", "m"]])

    def test_oversize_in_input_order(self):
        items = [("s", 20), ("t", 1), ("u", 50), ("v", 11)]
        self.assertEqual(pack(items, 10)["oversize"], ["s", "u", "v"])

    def test_zero_size_items(self):
        self.assertEqual(pack([("a", 0), ("b", 0)], 5),
                         {"bins": [["a", "b"]], "free": [5], "oversize": [], "unplaced": []})
        self.assertEqual(pack([("a", 0)], 5, max_bins=0)["unplaced"], ["a"])
        self.assertEqual(pack([("a", 0), ("b", 5), ("c", 5)], 5)["bins"], [["b", "a"], ["c"]])

    def test_unplaced_then_smaller_fits(self):
        items = [("a", 7), ("b", 6), ("c", 5), ("d", 3), ("e", 2)]
        self.assertEqual(pack(items, 10, max_bins=1), ref_pack(items, 10, 1))
        self.assertEqual(pack(items, 10, max_bins=1)["unplaced"], ["b", "c", "e"])

    def test_validation_before_packing(self):
        for args in [([("a", 1)], 0, None), ([("a", 1)], True, None), ([("a", 1)], 2.0, None),
                     ([("a", 1)], 5, -1), ([("a", 1)], 5, True), ([("a", 1)], 5, 1.0),
                     ([("a", 1), ("b", -1)], 5, None), ([("a", True)], 5, None),
                     ([("a", 1), ("b", 2.5)], 5, None)]:
            with self.assertRaises(ValueError):
                pack(*args)

    def test_generator_input(self):
        items = random_items(random.Random(53), 40, 10)
        self.assertEqual(pack((x for x in items), 10), ref_pack(items, 10))

    def test_many_equal_items(self):
        items = [(i, 3) for i in range(100)] + [(f"b{i}", 4) for i in range(30)]
        self.assertEqual(pack(items, 10, 40), ref_pack(items, 10, 40))


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from loadplan import pack

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = pack(*args)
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
