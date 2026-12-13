"""Ranked phrase completion.

See README.md for the rules.
"""

import heapq
from bisect import bisect_left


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


def _prefix_range(keys, prefix):
    """[lo, hi) of the sorted `keys` that start with `prefix`."""
    lo = bisect_left(keys, prefix)
    hi = lo
    n = len(keys)
    # Advance with galloping, then binary search for the first key not starting with prefix.
    step = 1
    while hi + step <= n and keys[hi + step - 1].startswith(prefix):
        hi += step
        step *= 2
    while step > 1:
        step //= 2
        if hi + step <= n and keys[hi + step - 1].startswith(prefix):
            hi += step
    while hi < n and keys[hi].startswith(prefix):
        hi += 1
    return lo, hi


def complete(entries, queries, k=5):
    """Return the top `k` completions (display strings) for each query, in query order."""
    if type(k) is not int or k < 0:
        raise ValueError("k must be a non-negative int")
    candidates = [c for c in _merge(entries) if c[1] >= 0]
    # Rank key per candidate (tier excluded); index into `candidates` by position in `order`.
    candidates.sort(key=lambda c: c[0])
    norms = [c[0] for c in candidates]
    rank = [(-c[1], len(c[0]), c[0]) for c in candidates]
    # Word starts after the first word: (suffix, candidate index), sorted.
    suffixes = []
    for index, norm in enumerate(norms):
        start = norm.find(" ")
        while start != -1:
            suffixes.append((norm[start + 1:], index))
            start = norm.find(" ", start + 1)
    suffixes.sort()
    suffix_keys = [s for s, _ in suffixes]
    suffix_owner = [i for _, i in suffixes]
    cache = {}
    results = []
    for query in queries:
        q = _normalize(query)
        hit = cache.get(q)
        if hit is None:
            hit = cache[q] = _answer(q, k, norms, rank, candidates, suffix_keys, suffix_owner)
        results.append(list(hit))
    return results


def _answer(q, k, norms, rank, candidates, suffix_keys, suffix_owner):
    if k == 0:
        return []
    lo, hi = _prefix_range(norms, q)
    first = heapq.nsmallest(k, range(lo, hi), key=rank.__getitem__)
    out = [candidates[i][2] for i in first]
    if len(out) == k or not q:
        return out
    slo, shi = _prefix_range(suffix_keys, q)
    seen = set()
    second = []
    for pos in range(slo, shi):
        index = suffix_owner[pos]
        if index in seen or lo <= index < hi:
            continue  # already counted, or a tier-0 match
        seen.add(index)
        second.append(index)
    second = heapq.nsmallest(k - len(out), second, key=rank.__getitem__)
    out.extend(candidates[i][2] for i in second)
    return out
