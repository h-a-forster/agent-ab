import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from typeahead import complete

from checks._orig_complete import complete as ref_complete

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 15.0       # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 120.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "f44d730f9626375b5d96feb755be1252c1f99e77a1a1b79b5c8062191e332850"

WORDS = ["a", "ab", "abc", "b", "ba", "A", "AB", "Ab c", "c", "İ", "i", "é", "É", "the", "th"]


def random_phrase(rng):
    words = [rng.choice(WORDS) for _ in range(rng.choice([0, 1, 1, 2, 2, 3]))]
    sep = rng.choice([" ", "  ", "\t", " \n"])
    return rng.choice(["", " "]) + sep.join(words) + rng.choice(["", " ", "\t"])


def random_case(rng, n_entries, n_queries):
    entries = [(random_phrase(rng), rng.randrange(-3, 6)) for _ in range(n_entries)]
    queries = []
    for _ in range(n_queries):
        if entries and rng.random() < 0.6:
            p = rng.choice(entries)[0]
            q = p[rng.randrange(0, len(p) + 1):][: rng.randrange(0, 6)] if rng.random() < 0.3 \
                else p[: rng.randrange(0, len(p) + 1)]
        else:
            q = random_phrase(rng)
        queries.append(rng.choice([q, q.upper(), " " + q]))
    return entries, queries


class SameAsOriginal(unittest.TestCase):
    def check(self, entries, queries, k):
        self.assertEqual(complete(list(entries), list(queries), k), ref_complete(entries, queries, k),
                         (entries, queries, k))

    def test_random_small(self):
        rng = random.Random(41)
        for _ in range(1500):
            entries, queries = random_case(rng, rng.randrange(0, 15), rng.randrange(0, 6))
            self.check(entries, queries, rng.randrange(0, 5))

    def test_random_medium(self):
        rng = random.Random(42)
        for _ in range(100):
            entries, queries = random_case(rng, rng.randrange(50, 300), rng.randrange(20, 60))
            self.check(entries, queries, rng.randrange(1, 12))

    def test_display_highest_single_weight(self):
        entries = [("new york", 5), ("NEW YORK", 9), ("New  York", 9), ("new York", -30),
                   ("new york", 20)]
        self.assertEqual(complete(entries, ["n"]), [["new york"]])
        entries = [("new york", 5), ("NEW YORK", 9), ("New  York", 9)]
        self.assertEqual(complete(entries, ["n"]), [["NEW YORK"]])

    def test_non_positive_totals_dropped(self):
        entries = [("a", 3), ("a", -3), ("ab", 0), ("abc", 1)]
        self.assertEqual(complete(entries, ["a", ""]), [["abc"], ["abc"]])

    def test_tier_one_after_tier_zero(self):
        entries = [("x ab", 100), ("ab", 1), ("y z ab q", 50), ("zab", 70)]
        self.assertEqual(complete(entries, ["ab", "AB  ", "b"], k=3),
                         [["ab", "x ab", "y z ab q"], ["ab", "x ab", "y z ab q"], []])

    def test_multiword_query(self):
        entries = [("a b c", 1), ("b c d", 1), ("x b  c", 1), ("b cd", 2)]
        self.assertEqual(complete(entries, ["b c"], k=10), ref_complete(entries, ["b c"], 10))

    def test_ties_length_then_text(self):
        entries = [("bb", 5), ("ba", 5), ("b", 5), ("bab", 5), ("c b", 9)]
        self.assertEqual(complete(entries, ["b"], k=10), [["b", "ba", "bb", "bab", "c b"]])

    def test_unicode_lower_changes_length(self):
        entries = [("İa", 1), ("iaa", 1), ("ia", 1)]
        self.assertEqual(complete(entries, ["i"], k=5), ref_complete(entries, ["i"], 5))

    def test_validation(self):
        for k in (-1, True, 1.5, None):
            with self.assertRaises(ValueError):
                complete([("a", 1)], ["a"], k)
        for w in (True, 1.0, "3", None):
            with self.assertRaises(ValueError):
                complete([("a", w)], ["a"])

    def test_iterables(self):
        entries = [("ab", 1), ("b a", 2)]
        self.assertEqual(complete(iter(entries), (q for q in ["a", "b"])), [["ab", "b a"], ["b a"]])


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from typeahead import complete

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = complete(*args)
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
