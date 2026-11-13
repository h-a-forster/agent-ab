"""Ranked phrase completion.

See README.md for the rules.
"""


def _normalize(text):
    return " ".join(text.lower().split())


def _merge(entries):
    """Merge entries with the same normalized phrase.

    Returns a list of (norm, total_weight, display) in first-seen order.
    """
    merged = {}
    for phrase, weight in entries:
        if type(weight) is not int:
            raise ValueError(f"weight must be an int, got {weight!r}")
        norm = _normalize(phrase)
        if not norm:
            continue
        display = " ".join(phrase.split())
        if norm not in merged:
            merged[norm] = [weight, weight, display]
        else:
            slot = merged[norm]
            slot[0] += weight
            if weight > slot[1]:
                slot[1] = weight
                slot[2] = display
    return [(norm, total, display) for norm, (total, _, display) in merged.items()]


def complete(entries, queries, k=5):
    """Return the top `k` completions (display strings) for each query, in query order."""
    if type(k) is not int or k < 0:
        raise ValueError("k must be a non-negative int")
    candidates = [c for c in _merge(entries) if c[1] > 0]
    results = []
    cache = {}
    for query in queries:
        q = _normalize(query)
        if q in cache:
            results.append(list(cache[q]))
            continue
        scored = []
        for norm, total, display in candidates:
            if norm.startswith(q):
                tier = 0
            elif " " + q in norm:
                tier = 1
            else:
                continue
            scored.append((tier, -total, len(norm), norm, display))
        scored.sort()
        cache[q] = [item[4] for item in scored[:k]]
        results.append(list(cache[q]))
    return results
