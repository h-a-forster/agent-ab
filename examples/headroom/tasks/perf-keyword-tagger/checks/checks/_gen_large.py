"""Deterministic large input for the timing test."""

import random

SYLLABLES = ["ka", "lo", "mi", "ne", "ru", "sa", "to", "vi", "ze", "po", "an", "el", "is", "or", "um"]


def _word(rng):
    return "".join(rng.choice(SYLLABLES) for _ in range(rng.randrange(1, 4)))


def make_input(n_words=100_000, n_keywords=3000, seed=5):
    rng = random.Random(seed)
    vocab = [_word(rng) for _ in range(4000)]
    parts = []
    for _ in range(n_words):
        w = rng.choice(vocab)
        r = rng.random()
        if r < 0.1:
            w = w.capitalize()
        elif r < 0.12:
            w = w.upper()
        elif r < 0.14:
            w = w + rng.choice(",.;!")
        elif r < 0.15:
            w = w + "_x"
        parts.append(w)
        parts.append(rng.choice([" ", " ", " ", " ", "  ", "\n", "\t "]))
    text = "".join(parts)
    keywords = []
    for k in range(n_keywords):
        words = [rng.choice(vocab) for _ in range(rng.choice([1, 1, 2, 2, 3]))]
        phrase = rng.choice([" ", "  "]).join(words)
        if rng.random() < 0.2:
            phrase = phrase.title()
        keywords.append((phrase, f"L{k}"))
    return text, keywords
