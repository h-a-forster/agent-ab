import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from terrain import label_regions

from checks._orig_regions import label_regions as ref_label

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 10.0       # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 90.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "16a6b7956f6c56af53ad833e022120faffc9c8364bc5a291c464704a6b604201"


def random_rows(rng, height, width, alphabet):
    return ["".join(rng.choice(alphabet) for _ in range(rng.randrange(0, width + 1)))
            for _ in range(height)]


class SameAsOriginal(unittest.TestCase):
    def check(self, rows, min_size):
        self.assertEqual(label_regions(list(rows), min_size), ref_label(rows, min_size),
                         (rows, min_size))

    def test_random_small(self):
        rng = random.Random(31)
        for _ in range(1500):
            rows = random_rows(rng, rng.randrange(0, 7), rng.randrange(0, 8), "aAbB1.# ")
            self.check(rows, rng.randrange(1, 4))

    def test_random_dense_letters(self):
        rng = random.Random(32)
        for _ in range(800):
            rows = random_rows(rng, rng.randrange(1, 9), rng.randrange(1, 9), "aAAA.")
            self.check(rows, rng.randrange(1, 6))

    def test_random_medium(self):
        rng = random.Random(33)
        for _ in range(40):
            rows = random_rows(rng, rng.randrange(10, 30), rng.randrange(10, 30), "aAbBzZ09_-. ")
            self.check(rows, rng.randrange(1, 5))

    def test_unicode_letters(self):
        rng = random.Random(34)
        for _ in range(300):
            rows = random_rows(rng, rng.randrange(1, 6), rng.randrange(1, 6), "éÉßǅ1.")
            self.check(rows, 1)

    def test_diagonals_need_both_upper(self):
        self.assertEqual(label_regions(["A.", ".A"]), ([[1, 0], [0, 1]], [("A", 2, (0, 0))]))
        self.assertEqual(label_regions(["A.", ".a"])[1], [("A", 1, (0, 0)), ("a", 1, (1, 1))])
        self.assertEqual(label_regions([".A", "A."])[1], [("A", 2, (0, 1))])
        self.assertEqual(label_regions(["1.", ".1"])[1], [("1", 1, (0, 0)), ("1", 1, (1, 1))])

    def test_case_mixed_region_first_char(self):
        self.assertEqual(label_regions(["..b", "BbB"]), ref_label(["..b", "BbB"], 1))

    def test_ragged_no_cell_beyond_row(self):
        rows = ["aaa", "a", "aaa"]
        self.assertEqual(label_regions(rows), ref_label(rows, 1))
        rows = ["AAA", "", "AAA"]
        self.assertEqual(label_regions(rows), ref_label(rows, 1))

    def test_small_regions_do_not_use_numbers(self):
        rows = ["a.bb.c", "......", "dd.eee"]
        self.assertEqual(label_regions(rows, 2), ref_label(rows, 2))
        self.assertEqual(label_regions(rows, 4), ([[0] * 6, [0] * 6, [0] * 6], []))

    def test_min_size_validation(self):
        for bad in (0, -1, True, 1.0, "2", None):
            with self.assertRaises(ValueError):
                label_regions(["a"], bad)

    def test_iterable_rows(self):
        rows = ["aA", "Ab"]
        self.assertEqual(label_regions(iter(rows)), ref_label(rows, 1))
        self.assertEqual(label_regions([]), ([], []))

    def test_long_snake(self):
        width = 60
        rows = []
        for r in range(40):
            if r % 2 == 0:
                rows.append("a" * width)
            else:
                rows.append(("." * (width - 1) + "a") if r % 4 == 1 else ("a" + "." * (width - 1)))
        self.assertEqual(label_regions(rows), ref_label(rows, 1))


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from terrain import label_regions

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = label_regions(*args)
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
