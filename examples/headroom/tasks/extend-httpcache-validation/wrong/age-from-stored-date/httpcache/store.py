"""In-memory response store with Vary variants."""

from dataclasses import dataclass

from .headers import split_list
from .messages import Request, Response


@dataclass
class CacheEntry:
    request: Request
    response: Response
    response_time: int
    initial_age: int


def _sel(request, name):
    values = request.headers.get_all(name)
    if not values:
        return None
    return ", ".join(v.strip() for v in values)


def vary_names(response):
    return [m.lower() for m in split_list(response.headers.get_all("Vary"))]


def matches(entry, request):
    return all(_sel(request, n) == _sel(entry.request, n) for n in vary_names(entry.response))


class MemoryStore:
    """Maps cache keys to lists of variants, oldest first."""

    def __init__(self):
        self._entries = {}

    def select(self, key, request):
        for entry in reversed(self._entries.get(key, [])):
            if matches(entry, request):
                return entry
        return None

    def add(self, key, entry):
        if not isinstance(entry, CacheEntry):
            raise TypeError("MemoryStore only holds CacheEntry objects")
        kept = [e for e in self._entries.get(key, []) if not matches(e, entry.request)]
        kept.append(entry)
        self._entries[key] = kept

    def touch(self, key, entry):
        variants = [e for e in self._entries.get(key, []) if e is not entry]
        variants.append(entry)
        self._entries[key] = variants

    def remove(self, key, entry):
        variants = [e for e in self._entries.get(key, []) if e is not entry]
        if variants:
            self._entries[key] = variants
        else:
            self._entries.pop(key, None)

    def delete(self, key):
        return self._entries.pop(key, None) is not None

    def keys(self):
        return list(self._entries)

    def clear(self):
        self._entries.clear()

    def __len__(self):
        return sum(len(v) for v in self._entries.values())
