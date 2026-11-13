"""Deterministic large input for the timing test."""

import random


def make_input(n=200_000, seed=12):
    rng = random.Random(seed)
    customers = []
    for i in range(n):
        arrival = rng.randrange(0, n * 2)
        service = rng.randrange(20, 160)
        priority = rng.choice([0, 0, 0, 1, 1, 2])
        patience = None if rng.random() < 0.3 else rng.randrange(0, 3000)
        customers.append((f"c{i}", arrival, service, priority, patience))
    return customers, 44
