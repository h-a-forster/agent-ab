`httpcache` (read `README.md`) caches GET responses using a plain `max-age`. Extend it to the
cache semantics below. It is a **private** (single-user) cache. This text is the complete
specification of what will be checked; where it differs from the HTTP RFCs, follow this text.
The work touches at least `freshness.py`, `store.py` and `client.py`; add modules as you like.

The check uses only this public API: `CachingClient(transport, clock, store=None)` with
`.send(request)` and `.stats`, `CacheStats`, `Request`, `Response`, `Headers`, `FakeClock`,
`parse_cache_control`, `delta_seconds`, `parse_http_date`, `format_http_date`, `normalize_url`
and `origin`. Those keep their current behaviour except where this text changes it. You may
change `MemoryStore`, `CacheEntry` and the freshness helpers freely. README invariants 1, 2, 4,
6 and 7 still hold; invariants 3, 5 and 8 change as described below.

## Definitions

- *The directives of* a request or response are `parse_cache_control(message.headers)`. A
  directive *is present* when its name is a key, whatever its value. `no-cache` with a value
  (`no-cache="Set-Cookie"`) counts exactly like plain `no-cache`.
- *D(v)* is `delta_seconds(v)`; *invalid* means it returns `None`.
- A date header is read with `parse_http_date`; an unparsable date counts as absent.
- Every call of the transport is an *exchange* with `request_time` = `clock.now()` read
  immediately before calling the transport and `response_time` = `clock.now()` read
  immediately after it returns. (Test transports advance the clock to simulate latency.)

## 1. Freshness lifetime

The lifetime of a stored response is computed from its (current) stored headers:
- if `max-age` is present: D(its value), or 0 if invalid;
- else if `Expires` is present: `max(0, expires - date)`, where `date` is the stored
  response's `Date`, or, if that is absent, the `response_time` of the entry (see 2); an
  `Expires` that does not parse gives 0;
- otherwise 0. There is no heuristic freshness. `s-maxage`, `proxy-revalidate`, `public` and
  `private` have no effect on anything.

## 2. Age

When a response is stored, and when a stored entry is updated by a 304 (section 6), compute
from *that exchange* (its times and the headers of the response the transport returned in it,
i.e. the 304 itself for an update):
- `age_value` = D(the first `Age` value), or 0 if absent or invalid;
- `date_value` = the response's `Date`, or `response_time` if absent;
- `apparent_age = max(0, response_time - date_value)`;
- `corrected_age_value = age_value + (response_time - request_time)`;
- `initial_age = max(apparent_age, corrected_age_value)`.

The entry remembers `initial_age` and `response_time` (replaced on a 304 update). At time
`now` its `current_age = initial_age + (now - response_time)`. A stored response is *fresh*
when `current_age < lifetime` and *stale* otherwise; its `staleness` is
`current_age - lifetime`.

## 3. Storing

A response returned by the transport for a GET is *storable* when all of these hold:
- the request has no `no-store` directive and the response has no `no-store` directive;
- its status is one of 200, 203, 204, 300, 301, 308, 404, 410;
- no member of its `Vary` header (section 4) is `*`;
- its lifetime (section 1, with this exchange's `response_time`) is positive, or it has an
  `ETag` or a `Last-Modified` header.

An `Authorization` request header and the `private`, `public` and `s-maxage` directives do not
prevent storing. The store keeps copies of the request and the response. `stats.stores` grows
by 1 each time a response is stored (not when a 304 updates an entry).

## 4. Variants and `Vary`

The store may hold several *variants* (stored request/response pairs) per key
`("GET", normalize_url(url))`. The *Vary names* of a variant are all members of all `Vary`
fields of its stored response, split with `split_list` and compared case-insensitively. A
request *matches* a variant when, for every Vary name, `sel(request, name) == sel(stored
request, name)`, where `sel` is `None` if the request has no field of that name, and otherwise
all values of that field in order, each stripped of surrounding whitespace, joined with
`", "`. So `Accept-Encoding: gzip, br` in one field equals `gzip` and `br` in two fields,
`GZIP` differs from `gzip`, and an absent header differs from an empty one. A variant without
Vary names matches every request.

*Lookup* selects, among the key's variants that match the request, the one stored most
recently (an entry updated by a 304 counts as stored at that moment). *Storing* a response
first removes every variant of the key that the new request matches, then adds the new one.
A 304 update keeps the variant's stored request as it was.

## 5. `send()` for GET

a. If the request has `no-store`: forward it and return the response as a MISS. No lookup;
   nothing is stored or removed.
b. Otherwise look up a variant. It may be *served without contacting the origin* only when
   all of these hold: neither the request nor the stored response has `no-cache`; if the
   request has `max-age=N`, `current_age <= N`; if the request has `min-fresh=N`,
   `lifetime - current_age >= N`; and either the stored response is fresh, or the request has
   `max-stale`, the stored response has no `must-revalidate`, and `max-stale` has no value
   (`None`: any staleness is accepted) or its value N satisfies `staleness <= N`. An invalid N
   in request `max-age`, `min-fresh` or `max-stale=N` counts as 0. A fresh response served
   this way is a HIT; a stale one is a STALE.
c. If no variant can be served that way and the request has `only-if-cached`: return
   `Response(504)` with an empty body and no header other than `X-Cache: MISS`, without
   calling the transport.
d. If no variant was found: forward the request, store the response if storable, return it
   as a MISS.
e. If a variant was found but cannot be served, *validate* it: send the transport a copy of the
   request with `If-None-Match: <the stored ETag>` added when the stored response has an
   `ETag`, and `If-Modified-Since: <the stored Last-Modified>` added when it has
   `Last-Modified` (values copied verbatim; both when both exist; with neither, an unchanged
   copy is sent). The caller's request is never modified. (Requests in the check never carry
   these two headers themselves.) Then, by the status the transport returned:
   - 304, when at least one validator header was sent: section 6.
   - 500, 502, 503 or 504: if the stored response has neither `must-revalidate` nor
     `no-cache` and the request has no `no-cache`, serve the stored response as a STALE;
     otherwise return the error response as a MISS. Either way the store is unchanged.
   - anything else: remove the variant that was validated, store the new response if
     storable, and return it as a MISS.

## 6. 304 Not Modified

If the 304 has an `ETag`, the stored response has an `ETag`, and the two strings differ, the 304
does not apply: remove the validated variant, forward the caller's request again without the
validator headers (a second transport call: the only case where one `send()` calls the
transport twice), and continue as in 5d with that response.

Otherwise update the entry: for every header name in the 304 except `Content-Length`,
`Content-Encoding` and `Transfer-Encoding`, all of the stored response's fields with that name
are replaced by all of the 304's fields with that name (in the 304's order); other stored
headers, the stored status and the stored body stay. Then recompute `initial_age` and
`response_time` from this exchange (section 2, using the 304's own `Date` and `Age`) and serve
the updated response as a REVALIDATED.

## 7. What `send()` returns

- HIT, STALE and REVALIDATED responses are copies of the stored response (stored status and
  body) carrying exactly one `Age` header: the `current_age` at the clock reading taken when
  `send()` returns, in decimal.
- MISS responses are copies of the transport's response with nothing changed except the
  `X-Cache` header.
- Every response carries exactly one `X-Cache` header: `HIT`, `STALE`, `REVALIDATED` or
  `MISS`.
- `CacheStats` gains `stale` and `revalidated` next to `hits`, `misses` and `stores` (all
  starting at 0). Each `send()` adds 1 to exactly one of `hits` (HIT), `stale` (STALE),
  `revalidated` (REVALIDATED) or `misses` (MISS, including the 504 of 5c and every non-GET
  request).

## 8. Other methods and invalidation

HEAD, OPTIONS and TRACE are forwarded with no cache interaction (MISS). Every other method
except GET is *unsafe*: it is forwarded, and if the response status is between 200 and 399
inclusive, every variant of the request URL's key is removed, and so is every variant of the
key of the first `Location` value and of the first `Content-Location` value of the response,
when that value is same-origin: a value that starts with `/` but not `//` is a path on the
request URL's origin (the URL is `scheme://host` plus `:port` when the port is not the
default, followed by the value); a value for which `origin(value)` succeeds counts when it
equals `origin(request URL)`; every other value (another origin, a relative path such as
`b/c`, `//host/x`, anything unparsable) is ignored. Unsafe requests answered with other
statuses remove nothing.
