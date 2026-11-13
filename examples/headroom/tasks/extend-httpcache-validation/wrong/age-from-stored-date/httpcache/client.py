"""The caching client."""

from dataclasses import dataclass

from .cachecontrol import delta_seconds, parse_cache_control
from .freshness import current_age, freshness_lifetime, initial_age, lifetime
from .messages import Request, Response
from .store import CacheEntry, MemoryStore, vary_names
from .urls import DEFAULT_PORTS, cache_key, origin

CACHE_STATUS_HEADER = "X-Cache"
STORABLE_STATUSES = {200, 203, 204, 300, 301, 308, 404, 410}
ERROR_STATUSES = {500, 502, 503, 504}
PASS_THROUGH = {"HEAD", "OPTIONS", "TRACE"}
NOT_MERGED = {"content-length", "content-encoding", "transfer-encoding"}


@dataclass
class CacheStats:
    hits: int = 0
    misses: int = 0
    stores: int = 0
    stale: int = 0
    revalidated: int = 0


def _delta_or_zero(value):
    seconds = delta_seconds(value)
    return 0 if seconds is None else seconds


class CachingClient:
    def __init__(self, transport, clock, store=None):
        self.transport = transport
        self.clock = clock
        self.store = store if store is not None else MemoryStore()
        self.stats = CacheStats()

    def send(self, request):
        if not isinstance(request, Request):
            raise TypeError("send() takes a Request")
        if request.method in PASS_THROUGH:
            return self._miss(self._exchange(request)[0])
        if request.method != "GET":
            response, _, _ = self._exchange(request)
            if 200 <= response.status <= 399:
                self._invalidate(request, response)
            return self._miss(response)

        req_cc = parse_cache_control(request.headers)
        if "no-store" in req_cc:
            return self._miss(self._exchange(request)[0])

        key = cache_key(request.method, request.url)
        entry = self.store.select(key, request)
        if entry is not None:
            served = self._serve_without_origin(entry, req_cc, self.clock.now())
            if served is not None:
                return self._from_store(entry, served)
        if "only-if-cached" in req_cc:
            self.stats.misses += 1
            return self._label(Response(504), "MISS")
        if entry is None:
            return self._fetch_and_store(key, request)
        return self._validate(key, request, req_cc, entry)

    # -- serving -----------------------------------------------------------------------

    def _serve_without_origin(self, entry, req_cc, now):
        res_cc = parse_cache_control(entry.response.headers)
        if "no-cache" in req_cc or "no-cache" in res_cc:
            return None
        age = current_age(entry, now)
        life = lifetime(entry)
        if "max-age" in req_cc and not age <= _delta_or_zero(req_cc["max-age"]):
            return None
        if "min-fresh" in req_cc and not life - age >= _delta_or_zero(req_cc["min-fresh"]):
            return None
        if age < life:
            return "HIT"
        if "max-stale" not in req_cc or "must-revalidate" in res_cc:
            return None
        if req_cc["max-stale"] is None or age - life <= _delta_or_zero(req_cc["max-stale"]):
            return "STALE"
        return None

    def _from_store(self, entry, label):
        response = entry.response.copy()
        response.headers.set("Age", str(current_age(entry, self.clock.now())))
        if label == "HIT":
            self.stats.hits += 1
        elif label == "STALE":
            self.stats.stale += 1
        else:
            self.stats.revalidated += 1
        return self._label(response, label)

    # -- origin ------------------------------------------------------------------------

    def _exchange(self, request):
        request_time = self.clock.now()
        response = self.transport(request.copy())
        if not isinstance(response, Response):
            raise TypeError("the transport must return a Response")
        return response, request_time, self.clock.now()

    def _fetch_and_store(self, key, request):
        return self._store_and_return(key, request, *self._exchange(request))

    def _store_and_return(self, key, request, response, request_time, response_time):
        if self._storable(request, response, response_time):
            self.store.add(key, CacheEntry(request.copy(), response.copy(), response_time,
                                           initial_age(response, request_time, response_time)))
            self.stats.stores += 1
        return self._miss(response)

    def _validate(self, key, request, req_cc, entry):
        conditional = request.copy()
        etag = entry.response.headers.get("ETag")
        last_modified = entry.response.headers.get("Last-Modified")
        if etag is not None:
            conditional.headers.set("If-None-Match", etag)
        if last_modified is not None:
            conditional.headers.set("If-Modified-Since", last_modified)
        response, request_time, response_time = self._exchange(conditional)

        if response.status == 304 and (etag is not None or last_modified is not None):
            new_etag = response.headers.get("ETag")
            if new_etag is not None and etag is not None and new_etag != etag:
                self.store.remove(key, entry)
                return self._fetch_and_store(key, request)
            self._merge(entry, response)
            entry.response_time = response_time
            entry.initial_age = initial_age(entry.response, request_time, response_time)
            self.store.touch(key, entry)
            return self._from_store(entry, "REVALIDATED")

        if response.status in ERROR_STATUSES:
            res_cc = parse_cache_control(entry.response.headers)
            if not ({"must-revalidate", "no-cache"} & res_cc.keys()) and "no-cache" not in req_cc:
                return self._from_store(entry, "STALE")
            return self._miss(response)

        self.store.remove(key, entry)
        return self._store_and_return(key, request, response, request_time, response_time)

    @staticmethod
    def _merge(entry, not_modified):
        stored = entry.response.headers
        for name in not_modified.headers.names():
            if name in NOT_MERGED:
                continue
            values = not_modified.headers.get_all(name)
            original = [n for n, _ in not_modified.headers.items() if n.lower() == name][0]
            stored.set(original, values[0])
            for value in values[1:]:
                stored.add(original, value)

    @staticmethod
    def _storable(request, response, response_time):
        if "no-store" in parse_cache_control(request.headers):
            return False
        if "no-store" in parse_cache_control(response.headers):
            return False
        if response.status not in STORABLE_STATUSES:
            return False
        if "*" in vary_names(response):
            return False
        if freshness_lifetime(response, response_time) > 0:
            return True
        return "ETag" in response.headers or "Last-Modified" in response.headers

    # -- invalidation ------------------------------------------------------------------

    def _invalidate(self, request, response):
        self.store.delete(cache_key("GET", request.url))
        request_origin = origin(request.url)
        scheme, host, port = request_origin
        base = f"{scheme}://{host}" if port == DEFAULT_PORTS[scheme] else f"{scheme}://{host}:{port}"
        for header in ("Location", "Content-Location"):
            value = response.headers.get(header)
            if value is None:
                continue
            if value.startswith("/") and not value.startswith("//"):
                target = base + value
            else:
                try:
                    if origin(value) != request_origin:
                        continue
                except ValueError:
                    continue
                target = value
            try:
                self.store.delete(cache_key("GET", target))
            except ValueError:
                continue

    # -- labels ------------------------------------------------------------------------

    def _miss(self, response):
        self.stats.misses += 1
        return self._label(response.copy(), "MISS")

    @staticmethod
    def _label(response, status):
        response.headers.set(CACHE_STATUS_HEADER, status)
        return response
