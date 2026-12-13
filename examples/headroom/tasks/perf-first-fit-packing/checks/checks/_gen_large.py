"""Deterministic large input for the timing test."""

import random


def make_input(n=200_000, seed=6):
    rng = random.Random(seed)
    items = []
    for i in range(n):
        r = rng.random()
        if r < 0.5:
            size = rng.randrange(300, 700)
        elif r < 0.9:
            size = rng.randrange(1, 300)
        elif r < 0.99:
            size = rng.randrange(700, 1001)
        else:
            size = rng.choice([0, 1001, 5000])
        items.append((f"i{i}", size))
    return items, 1000, None
