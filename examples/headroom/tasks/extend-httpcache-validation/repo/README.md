# httpcache

A small private (single-user) HTTP cache for client code. It sits in front of a transport
(any callable `Request -> Response`) and answers repeated GET requests from memory.

```python
from httpcache import CachingClient, FakeClock, Request, Response

clock = FakeClock(1_000_000)
client = CachingClient(lambda req: Response(200, {"Cache-Control": "max-age=60"}, b"hi"), clock)
client.send(Request("GET", "http://example.com/a"))   # X-Cache: MISS, stored
clock.advance(10)
client.send(Request("GET", "http://example.com/a"))   # X-Cache: HIT, Age: 10
```

## Modules

* `headers.py`       `Headers` (case-insensitive, order-preserving multi-map), `split_list`
* `messages.py`      `Request`, `Response`
* `dates.py`         `parse_http_date`, `format_http_date` (IMF-fixdate, epoch seconds)
* `urls.py`          `normalize_url`, `origin`, `cache_key`
* `cachecontrol.py`  `parse_cache_control`, `delta_seconds`
* `freshness.py`     freshness lifetime and age of a stored entry
* `store.py`         `CacheEntry`, `MemoryStore`
* `clock.py`         `FakeClock`, `SystemClock`
* `client.py`        `CachingClient`, `CacheStats`

## Current behaviour

* Only GET responses are cached. Every other method goes straight to the transport.
* A GET response is stored when its status is 200, it has no `no-store` directive and its
  `max-age` is positive. The store holds one entry per key.
* A stored response is fresh while `now - stored_at < max-age`, where `stored_at` is the
  clock reading taken after the transport returned.
* A fresh stored response is returned with an `Age` header (seconds since it was stored);
  otherwise the request goes to the transport.

## Invariants

1. `send()` returns a new `Response` object every time. Mutating it never changes what is
   stored or what later calls return.
2. The caller's `Request` is never mutated. The transport receives a copy; the store holds
   copies.
3. The transport is called at most once per `send()`.
4. All times are integer seconds from the injected clock. Nothing except `SystemClock` reads
   the system time.
5. Every response returned by `send()` carries exactly one `X-Cache` header: `HIT` when it was
   answered from the store, `MISS` when it came from the transport.
6. Header names are case-insensitive everywhere; `Headers` keeps fields in insertion order.
7. Cache keys are `(method, normalize_url(url))`: scheme and host case, the default port and
   the fragment do not split entries.
8. `CacheStats` counts every `send()` exactly once as a hit or a miss.

Run the tests with `python -m unittest discover -s tests -t .`.
