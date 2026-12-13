"""Deterministic large input for the timing test."""

import random

N_EVENTS = 200_000


def make_events(n=N_EVENTS, seed=2026):
    rng = random.Random(seed)
    events = []
    ids = []
    mid = 10_000
    for i in range(n):
        if i % 1000 == 0:
            mid += rng.randrange(-20, 21)
        r = rng.random()
        side = "B" if rng.random() < 0.5 else "S"
        trader = f"t{rng.randrange(200)}"
        qty = rng.randrange(1, 100)
        # Passive orders sit away from the touch; a few cross.
        offset = rng.randrange(-5, 60)
        price = mid - offset if side == "B" else mid + offset
        if r < 0.55:
            events.append(("limit", i, trader, side, price, qty))
            ids.append(i)
        elif r < 0.63:
            events.append(("ioc", i, trader, side, mid + (10 if side == "B" else -10), qty))
        elif r < 0.66:
            events.append(("market", i, trader, side, qty * 3))
        elif r < 0.88:
            events.append(("cancel", ids[rng.randrange(len(ids))] if ids else -1))
        else:
            target = ids[rng.randrange(len(ids))] if ids else -1
            events.append(("amend", target, rng.randrange(0, 120)))
    return events
