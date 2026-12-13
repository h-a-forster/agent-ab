"""Deterministic large input for the timing test."""

import random

SYL = ["ka", "lo", "mi", "ne", "ru", "sa", "to", "vi", "ze", "po", "an", "el", "is", "or", "um",
       "the", "new", "st", "ber", "ing"]


def make_input(n_entries=150_000, n_queries=30_000, seed=8):
    rng = random.Random(seed)
    vocab = ["".join(rng.choice(SYL) for _ in range(rng.randrange(1, 4))) for _ in range(6000)]
    phrases = [" ".join(rng.choice(vocab) for _ in range(rng.choice([1, 2, 2, 3, 4])))
               for _ in range(60_000)]
    entries = []
    for _ in range(n_entries):
        p = rng.choice(phrases)
        r = rng.random()
        if r < 0.2:
            p = p.title()
        elif r < 0.25:
            p = "  " + p.replace(" ", "   ") + " "
        entries.append((p, rng.randrange(-20, 400)))
    queries = []
    for _ in range(n_queries):
        p = rng.choice(phrases)
        if rng.random() < 0.4 and " " in p:
            p = p[p.index(" ") + 1:]
        q = p[: rng.randrange(1, min(len(p), 12) + 1)]
        if rng.random() < 0.1:
            q = q.upper() + " "
        queries.append(q)
    return entries, queries, 8
