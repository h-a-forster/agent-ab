import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from minisearch import search

from checks._orig_engine import search as ref_search

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 20.0       # stated in the prompt
WATCHDOG_S = 50.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 150.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "e9a6b19d3c0d98a0f6ebdb02204e08cb5049e58aeab92e5881ce7c9c9fec1e08"

WORDS = ["ab", "ab", "abc", "ba", "bab", "the", "of", "a", "x", "AB", "Ab-c", "ab.ab", "é",
         "abé", "c3", "33", "ca"]


def random_text(rng, n):
    return "".join(rng.choice(WORDS) + rng.choice([" ", " ", ", ", "-", "\n"]) for _ in range(n))


def random_query(rng):
    parts = []
    for _ in range(rng.randrange(0, 4)):
        w = rng.choice(WORDS)
        r = rng.random()
        if r < 0.2:
            parts.append(w + "*")
        elif r < 0.35:
            parts.append(rng.choice(["", "-"]) + '"' + w + " " + rng.choice(WORDS) + '"')
        elif r < 0.5:
            parts.append("-" + w + rng.choice(["", "*"]))
        elif r < 0.55:
            parts.append(rng.choice(['"', "-", "*", '""', '"' + w]))
        else:
            parts.append(w)
    return rng.choice([" ", "  ", "\t"]).join(parts)


def random_docs(rng, n):
    return [(rng.choice([f"d{i}", f"d{i % 3}", i]), random_text(rng, rng.randrange(0, 12)))
            for i in range(n)]


class SameAsOriginal(unittest.TestCase):
    def check(self, docs, queries, limit):
        self.assertEqual(search(list(docs), list(queries), limit), ref_search(docs, queries, limit),
                         (docs, queries, limit))

    def test_random_small(self):
        rng = random.Random(81)
        for _ in range(1200):
            self.check(random_docs(rng, rng.randrange(0, 8)),
                       [random_query(rng) for _ in range(rng.randrange(0, 5))], rng.randrange(0, 6))

    def test_random_medium(self):
        rng = random.Random(82)
        for _ in range(25):
            self.check(random_docs(rng, rng.randrange(30, 150)),
                       [random_query(rng) for _ in range(30)], rng.randrange(1, 20))

    def test_overlapping_phrases(self):
        docs = [("a", "ha ha ha ha"), ("b", "ha ha"), ("c", "ha ha ha")]
        self.assertEqual(search(docs, ['"ha ha"', "ha", '"ha ha ha"']),
                         [["a", "c", "b"], ["a", "c", "b"], ["a", "c"]])

    def test_ties_by_length_then_position(self):
        docs = [("z", "kk mm"), ("y", "kk"), ("x", "kk nn"), ("w", "kk")]
        self.assertEqual(search(docs, ["kk"]), [["y", "w", "z", "x"]])

    def test_query_forms(self):
        docs = [("a", "e-mail mailbox mail"), ("b", "mail the mailer"), ("c", "email")]
        queries = ["mail*", "e-mail", '"e mail"', "mail -mailer", "-mail* email", "the*",
                   "mail* -\"the mailer\"", '"mail*"', "m*", "-", '"unclosed', "mail mail"]
        self.assertEqual(search(docs, queries), ref_search(docs, queries))

    def test_limit(self):
        docs = random_docs(random.Random(83), 40)
        for limit in (0, 1, 3, 100):
            self.assertEqual(search(docs, ["ab"], limit), ref_search(docs, ["ab"], limit))
        for bad in (-1, True, 2.0, None):
            with self.assertRaises(ValueError):
                search(docs, ["ab"], bad)

    def test_iterables(self):
        docs = random_docs(random.Random(84), 20)
        queries = ["ab", "ba*"]
        self.assertEqual(search(iter(docs), iter(queries)), ref_search(docs, queries))


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from minisearch import search

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = search(*args)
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
