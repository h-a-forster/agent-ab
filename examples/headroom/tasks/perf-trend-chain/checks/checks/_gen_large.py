"""Deterministic large input for the timing test."""

import random


def make_input(n=100_000, seed=4):
    rng = random.Random(seed)
    values = []
    level = 0
    for _ in range(n):
        level += rng.randrange(-30, 34)
        r = rng.random()
        if r < 0.03:
            values.append(None)
        elif r < 0.1:
            values.append(level + rng.randrange(-500, 500))
        else:
            values.append(level)
    return values, 40, 3
