"""Ordering helpers shared by pairing and standings."""


def order_players(items, numbers, pid):
    """Sort ``items`` by the tuple ``numbers(item)`` descending, then by ``pid(item)`` ascending."""
    return sorted(items, key=lambda item: (*numbers(item), pid(item)), reverse=True)
