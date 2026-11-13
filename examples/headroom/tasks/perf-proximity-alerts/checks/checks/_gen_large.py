"""Deterministic large input for the timing test."""

import random


def make_input(n=100_000, seed=7):
    rng = random.Random(seed)
    pings = []
    t = 0
    for i in range(n):
        t += rng.randrange(0, 3)
        pings.append((f"p{i}", f"d{rng.randrange(2000)}", t,
                      rng.randrange(-5000, 5000), rng.randrange(-5000, 5000)))
    return pings, 150, 4000
