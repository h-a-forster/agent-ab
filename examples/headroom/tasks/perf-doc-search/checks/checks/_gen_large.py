"""Deterministic large input for the timing test."""

import random

SYL = ["ka", "lo", "mi", "ne", "ru", "sa", "to", "vi", "ze", "po", "an", "el", "is", "or", "um",
       "bri", "cha", "dex", "fu", "gor", "hal", "jin", "kel", "mar", "nox", "pel", "qua", "ros"]


def make_input(n_docs=20_000, n_queries=3000, seed=10):
    rng = random.Random(seed)
    vocab = sorted({"".join(rng.choice(SYL) for _ in range(rng.randrange(2, 5)))
                    for _ in range(60_000)})
    rng.shuffle(vocab)
    vocab = ["the", "of", "and", "a", "to", "in"] + vocab
    weights = [1.0 / (rank + 1) for rank in range(len(vocab))]
    docs = []
    for d in range(n_docs):
        words = rng.choices(vocab, weights, k=rng.randrange(20, 140))
        text = " ".join(w.capitalize() if rng.random() < 0.1 else w for w in words)
        text = text.replace(" ", rng.choice([" ", ", ", " - ", ". "]), rng.randrange(0, 10))
        docs.append((f"doc{d % 15000}", text))
    queries = []
    for _ in range(n_queries):
        parts = []
        for _ in range(rng.choice([1, 1, 2, 2, 3])):
            r = rng.random()
            w = rng.choice(vocab[300:20_000])
            if r < 0.15 and len(w) >= 6:
                parts.append(w[: rng.randrange(5, len(w) + 1)] + "*")
            elif r < 0.3:
                parts.append('"' + w + " " + rng.choices(vocab[:300], weights[:300])[0] + '"')
            elif r < 0.4:
                parts.append("-" + rng.choice(vocab[:2000]))
            else:
                parts.append(w)
        queries.append(" ".join(parts))
    return docs, queries, 10
