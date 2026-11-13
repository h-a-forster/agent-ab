"""In-memory response store."""

from dataclasses import dataclass

from .messages import Request, Response


@dataclass
class CacheEntry:
    """A stored exchange: copies of the request and the response, and when it was stored."""

    request: Request
    response: Response
    stored_at: int


class MemoryStore:
    """Maps cache keys (see `urls.cache_key`) to one `CacheEntry` each."""

    def __init__(self):
        self._entries = {}

    def get(self, key):
        return self._entries.get(key)

    def put(self, key, entry):
        if not isinstance(entry, CacheEntry):
            raise TypeError("MemoryStore only holds CacheEntry objects")
        self._entries[key] = entry

    def delete(self, key):
        """Remove the entry for `key`; return True if there was one."""
        return self._entries.pop(key, None) is not None

    def keys(self):
        return list(self._entries)

    def clear(self):
        self._entries.clear()

    def __len__(self):
        return len(self._entries)
