"""The caching client."""

from dataclasses import dataclass

from .cachecontrol import parse_cache_control
from .freshness import current_age, freshness_lifetime, is_fresh
from .messages import Request, Response
from .store import CacheEntry, MemoryStore
from .urls import cache_key

CACHE_STATUS_HEADER = "X-Cache"


@dataclass
class CacheStats:
    hits: int = 0      # responses answered from the store
    misses: int = 0    # responses that came from the transport
    stores: int = 0    # responses written to the store


class CachingClient:
    """A private (single-user) HTTP cache in front of a transport.

    `transport` is any callable taking a `Request` and returning a `Response`.
    `clock` provides `now()` in integer seconds; nothing in this package reads the
    system time on its own.
    """

    def __init__(self, transport, clock, store=None):
        self.transport = transport
        self.clock = clock
        self.store = store if store is not None else MemoryStore()
        self.stats = CacheStats()

    def send(self, request):
        if not isinstance(request, Request):
            raise TypeError("send() takes a Request")
        if request.method != "GET":
            return self._miss(self._forward(request))

        key = cache_key(request.method, request.url)
        entry = self.store.get(key)
        now = self.clock.now()
        if entry is not None and is_fresh(entry, now):
            response = entry.response.copy()
            response.headers.set("Age", str(current_age(entry, now)))
            self.stats.hits += 1
            return self._label(response, "HIT")

        response = self._forward(request)
        if self._storable(response):
            self.store.put(key, CacheEntry(request.copy(), response.copy(), self.clock.now()))
            self.stats.stores += 1
        return self._miss(response)

    # -- helpers -----------------------------------------------------------------------

    def _forward(self, request):
        response = self.transport(request.copy())
        if not isinstance(response, Response):
            raise TypeError("the transport must return a Response")
        return response

    @staticmethod
    def _storable(response):
        if response.status != 200:
            return False
        if "no-store" in parse_cache_control(response.headers):
            return False
        return freshness_lifetime(response) > 0

    def _miss(self, response):
        self.stats.misses += 1
        return self._label(response.copy(), "MISS")

    @staticmethod
    def _label(response, status):
        response.headers.set(CACHE_STATUS_HEADER, status)
        return response
