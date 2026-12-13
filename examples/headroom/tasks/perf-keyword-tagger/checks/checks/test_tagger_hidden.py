import json
import os
import random
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from kwtag import tag

from checks._orig_tagger import tag as ref_tag

WORKSPACE = Path(__file__).resolve().parents[1]
TIME_LIMIT_S = 10.0       # stated in the prompt
WATCHDOG_S = 30.0         # the child gives up once the call takes this long
PROCESS_TIMEOUT_S = 90.0  # last-resort stop for the whole child process
EXPECTED_DIGEST = "b3b0e257a5aab9c72923a084d09de711a463f29d6e4632946227db527127aa8b"

ALPHABET = ["a", "b", "A", "B", "c", " ", " ", "  ", "\t", "\n", "_", "#", "+", "-", ".", "é",
            "É", "1", "\u00a0", "ß"]
WORDS = ["a", "ab", "b", "ba", "A", "Ab", "aB", "c", "a#", "#a", "c++", "é", "É", "1a", "ß",
         "a_b", "-", "ab-", "a.b", "abc"]


def random_text(rng, n):
    return "".join(rng.choice(ALPHABET) for _ in range(n))


def random_keywords(rng, n):
    out = []
    for k in range(n):
        words = [rng.choice(WORDS) for _ in range(rng.choice([0, 1, 1, 2, 2, 3]))]
        sep = rng.choice([" ", "  ", "\t", " \n "])
        phrase = rng.choice(["", " "]) + sep.join(words) + rng.choice(["", " "])
        out.append((phrase, rng.choice([k, f"L{k}", None, ("t", k % 3)])))
    return out


class SameAsOriginal(unittest.TestCase):
    def check(self, text, keywords):
        self.assertEqual(tag(text, list(keywords)), ref_tag(text, keywords), (text, keywords))

    def test_random_small(self):
        rng = random.Random(21)
        for _ in range(3000):
            self.check(random_text(rng, rng.randrange(0, 30)), random_keywords(rng, rng.randrange(0, 8)))

    def test_random_medium(self):
        rng = random.Random(22)
        for _ in range(200):
            self.check(random_text(rng, rng.randrange(50, 400)), random_keywords(rng, rng.randrange(5, 40)))

    def test_word_texts(self):
        rng = random.Random(23)
        for _ in range(1000):
            text = "".join(rng.choice(WORDS) + rng.choice([" ", "  ", "\n", "", ",", "_"])
                           for _ in range(rng.randrange(0, 12)))
            self.check(text, random_keywords(rng, rng.randrange(1, 10)))

    def test_shorter_match_when_longest_blocked(self):
        kws = [("new", "A"), ("new york", "B")]
        self.assertEqual(tag("new yorker", kws), [(0, 3, "A")])
        self.assertEqual(tag("new york_", kws), [(0, 3, "A")])

    def test_first_keyword_wins_ties(self):
        kws = [("NEW  york", 1), ("new york", 2), ("new\tYORK", 3)]
        self.assertEqual(tag("New York", kws), [(0, 8, 1)])

    def test_ascii_only_folding(self):
        self.assertEqual(tag("École école", [("école", 1)]), [(6, 11, 1)])
        self.assertEqual(tag("STRASSE straße", [("STRAßE", 1)]), [(8, 14, 1)])

    def test_non_word_edges(self):
        kws = [("c++", "lang"), ("#tag", "h")]
        self.assertEqual(tag("c++ c++x a#tag #tag", kws), ref_tag("c++ c++x a#tag #tag", kws))

    def test_keywords_iterable(self):
        text = "ab ba ab"
        self.assertEqual(tag(text, ((k, v) for k, v in [("ab", 1), ("ba", 2)])),
                         [(0, 2, 1), (3, 5, 2), (6, 8, 1)])

    def test_unicode_whitespace(self):
        text = "a\u00a0b a\u2003\u2003b"
        self.assertEqual(tag(text, [("a b", 1)]), ref_tag(text, [("a b", 1)]))


PERF_SCRIPT = textwrap.dedent(
    """
    import faulthandler, hashlib, json, sys, time
    from checks._gen_large import make_input
    from kwtag import tag

    args = make_input()
    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    t0 = time.perf_counter()
    out = tag(*args)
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
