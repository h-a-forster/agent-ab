"""Deterministic large input for the timing test."""

import random


def make_input(n_events=200_000, seed=13):
    rng = random.Random(seed)
    skus = [f"sku{k}" for k in range(25)]
    lots = [(f"L{i}", rng.choice(skus), rng.randrange(0, 300), rng.randrange(1, 400))
            for i in range(40_000)]
    events = []
    day = 0
    next_lot = len(lots)
    for e in range(n_events):
        if e % 500 == 0:
            day += 1
        if rng.random() < 0.1:
            events.append(("receive", f"L{next_lot}", day, rng.choice(skus), rng.randrange(0, 400),
                           day + rng.randrange(-2, 300)))
            next_lot += 1
        else:
            events.append(("order", f"o{e}", day, rng.choice(skus), rng.randrange(1, 160),
                           "all" if rng.random() < 0.3 else "partial"))
    return lots, events
