"""Freshness of stored responses (explicit `max-age` only, no heuristics)."""

from .cachecontrol import delta_seconds, parse_cache_control


def freshness_lifetime(response):
    """Seconds the response stays fresh: its `max-age`, or 0 if absent or invalid."""
    seconds = delta_seconds(parse_cache_control(response.headers).get("max-age"))
    return seconds if seconds is not None else 0


def current_age(entry, now):
    """Seconds since the entry was stored (never negative)."""
    return max(0, now - entry.stored_at)


def is_fresh(entry, now):
    return current_age(entry, now) < freshness_lifetime(entry.response)
