"""Deterministic large input for the timing test."""

import random


def make_input(n=200_000, seed=9):
    rng = random.Random(seed)
    samples = []
    t = 0
    for _ in range(n):
        t += rng.randrange(0, 3)
        r = rng.random()
        if r < 0.02:
            value = None
        elif r < 0.05:
            value = rng.randrange(5000, 100_000)
        else:
            value = rng.randrange(1, 2000)
        samples.append((t, value))
    return samples, 100_000, 95, 50
