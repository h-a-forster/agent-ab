import unittest

from httpcache import (CachingClient, FakeClock, Headers, Request, Response, format_http_date,
                       normalize_url, parse_cache_control, parse_http_date)

T0 = 1_700_000_000
URL = "http://example.com/a"


class Origin:
    """Fake transport: returns queued responses (optionally `(response, latency)`), records
    copies of the requests it saw, and advances the clock by the latency."""

    def __init__(self, clock, responses):
        self.clock = clock
        self.queue = list(responses)
        self.seen = []

    def __call__(self, request):
        self.seen.append(request.copy())
        item = self.queue.pop(0)
        if isinstance(item, tuple):
            response, latency = item
            self.clock.advance(latency)
        else:
            response = item
        return response.copy()


def make(*responses, start=T0):
    clock = FakeClock(start)
    origin = Origin(clock, responses)
    return CachingClient(origin, clock), origin, clock


def get(client, url=URL, headers=None):
    return client.send(Request("GET", url, headers))


def ok(cc=None, body=b"x", status=200, extra=()):
    headers = [("Cache-Control", cc)] if cc is not None else []
    return Response(status, headers + list(extra), body)


def xcache(response):
    values = response.headers.get_all("X-Cache")
    assert len(values) == 1, values
    return values[0]


def age(response):
    values = response.headers.get_all("Age")
    assert len(values) == 1, values
    return int(values[0])


# ---------------------------------------------------------------- existing behaviour


class ExistingBehaviour(unittest.TestCase):
    def test_headers_case_insensitive_and_ordered(self):
        h = Headers([("Content-Type", "text/plain"), ("X-A", "1"), ("x-a", "2")])
        self.assertEqual(h.get("content-type"), "text/plain")
        self.assertEqual(h.get_all("X-a"), ["1", "2"])
        h.set("X-A", "3")
        self.assertEqual(h.items(), [("Content-Type", "text/plain"), ("X-A", "3")])

    def test_parsing_helpers(self):
        h = Headers([("Cache-Control", 'Max-Age=60, no-cache="Set-Cookie"'),
                     ("Cache-Control", "max-age=5, private")])
        self.assertEqual(parse_cache_control(h),
                         {"max-age": "60", "no-cache": "Set-Cookie", "private": None})
        self.assertEqual(parse_http_date("Sun, 06 Nov 1994 08:49:37 GMT"), 784111777)
        self.assertEqual(format_http_date(784111777), "Sun, 06 Nov 1994 08:49:37 GMT")
        self.assertEqual(normalize_url("HTTP://Example.COM:80#x"), "http://example.com/")

    def test_hit_after_miss(self):
        client, origin, clock = make(ok("max-age=60", b"hello"))
        first = get(client)
        self.assertEqual(xcache(first), "MISS")
        clock.advance(59)
        second = get(client)
        self.assertEqual(xcache(second), "HIT")
        self.assertEqual(age(second), 59)
        self.assertEqual(second.body, b"hello")
        self.assertEqual(len(origin.seen), 1)

    def test_expires_after_max_age(self):
        client, origin, clock = make(ok("max-age=60", b"1"), ok(None, b"2"))
        get(client)
        clock.advance(60)
        self.assertEqual(get(client).body, b"2")

    def test_post_not_cached(self):
        client, origin, _ = make(ok("max-age=60"), ok("max-age=60"))
        client.send(Request("POST", URL))
        client.send(Request("POST", URL))
        self.assertEqual(len(origin.seen), 2)
        self.assertEqual(client.stats.misses, 2)

    def test_key_normalisation(self):
        client, origin, _ = make(ok("max-age=60", b"k"))
        get(client, "http://example.com/a")
        r = get(client, "HTTP://EXAMPLE.com:80/a#frag")
        self.assertEqual((xcache(r), r.body), ("HIT", b"k"))

    def test_returned_responses_are_copies(self):
        client, _, _ = make(ok("max-age=60", b"orig"))
        first = get(client)
        first.headers.set("Cache-Control", "no-store")
        first.body = b"changed"
        second = get(client)
        second.headers.add("X-Mine", "1")
        third = get(client)
        self.assertEqual(third.body, b"orig")
        self.assertNotIn("X-Mine", third.headers)
        self.assertIsNot(second, third)

    def test_miss_is_transport_response_plus_label(self):
        client, _, _ = make(Response(200, [("Age", "5"), ("X-Cache", "origin"), ("X-B", "b")], b"m"))
        r = get(client)
        self.assertEqual(xcache(r), "MISS")
        self.assertEqual(r.headers.get_all("Age"), ["5"])
        self.assertEqual(r.headers.get("X-B"), "b")


# ---------------------------------------------------------------- lifetime and age


class Lifetime(unittest.TestCase):
    def test_s_maxage_ignored(self):
        client, origin, clock = make(ok("max-age=10, s-maxage=100", b"1"), ok(None, b"2"))
        get(client)
        clock.advance(9)
        self.assertEqual(xcache(get(client)), "HIT")
        clock.advance(1)
        self.assertEqual(get(client).body, b"2")

    def test_s_maxage_alone_is_not_freshness(self):
        client, origin, _ = make(ok("s-maxage=100", b"1"), ok("s-maxage=100", b"2"))
        get(client)
        self.assertEqual(get(client).body, b"2")
        self.assertEqual(client.stats.stores, 0)

    def test_private_and_authorization_are_stored(self):
        client, origin, _ = make(ok("private, max-age=60", b"p"))
        get(client, headers={"Authorization": "Bearer t"})
        r = get(client, headers={"Authorization": "Bearer t"})
        self.assertEqual((xcache(r), r.body), ("HIT", b"p"))

    def test_expires_minus_date(self):
        resp = Response(200, [("Date", format_http_date(T0)),
                              ("Expires", format_http_date(T0 + 100))], b"e")
        client, origin, clock = make(resp, ok(None, b"2"), start=T0 + 10)
        get(client)
        clock.advance(89)  # current age 99
        r = get(client)
        self.assertEqual((xcache(r), age(r)), ("HIT", 99))
        clock.advance(1)
        self.assertEqual(get(client).body, b"2")

    def test_expires_without_date_uses_response_time(self):
        resp = Response(200, [("Expires", format_http_date(T0 + 32))], b"e")
        client, origin, clock = make((resp, 2), ok(None, b"2"))
        get(client)  # response_time T0+2, lifetime 30, initial age 2
        clock.advance(27)
        self.assertEqual(age(get(client)), 29)
        clock.advance(1)
        self.assertEqual(get(client).body, b"2")

    def test_max_age_beats_expires(self):
        resp = ok("max-age=5", b"1", extra=[("Expires", format_http_date(T0 + 1000))])
        client, origin, clock = make(resp, ok(None, b"2"))
        get(client)
        clock.advance(5)
        self.assertEqual(get(client).body, b"2")

    def test_invalid_max_age_beats_expires(self):
        resp = ok("max-age=soon", b"1", extra=[("Expires", format_http_date(T0 + 1000))])
        client, origin, _ = make(resp, ok(None, b"2"))
        get(client)
        self.assertEqual(client.stats.stores, 0)
        self.assertEqual(get(client).body, b"2")

    def test_bad_or_past_expires_is_zero(self):
        for expires in ("0", format_http_date(T0 - 50)):
            with self.subTest(expires=expires):
                client, origin, _ = make(Response(200, [("Expires", expires)], b"1"),
                                         ok(None, b"2"))
                get(client)
                self.assertEqual(client.stats.stores, 0)
                self.assertEqual(get(client).body, b"2")

    def test_first_cache_control_directive_wins(self):
        resp = Response(200, [("Cache-Control", "max-age=10"), ("Cache-Control", "max-age=100")])
        client, origin, clock = make(resp, ok(None, b"2"))
        get(client)
        clock.advance(10)
        self.assertEqual(get(client).body, b"2")


class Age(unittest.TestCase):
    def test_age_header_counts(self):
        client, origin, clock = make(ok("max-age=60", extra=[("Age", "30")]), ok(None, b"2"))
        get(client)
        r = get(client)
        self.assertEqual((xcache(r), age(r)), ("HIT", 30))
        clock.advance(30)
        self.assertEqual(get(client).body, b"2")

    def test_latency_is_added(self):
        client, origin, clock = make((ok("max-age=60"), 5))
        get(client)
        self.assertEqual(age(get(client)), 5)
        clock.advance(10)
        self.assertEqual(age(get(client)), 15)

    def test_apparent_age_from_date(self):
        resp = ok("max-age=60", extra=[("Date", format_http_date(T0 - 20)), ("Age", "3")])
        client, _, _ = make(resp)
        get(client)
        self.assertEqual(age(get(client)), 20)

    def test_date_in_future_gives_no_apparent_age(self):
        resp = ok("max-age=60", extra=[("Date", format_http_date(T0 + 50))])
        client, _, _ = make((resp, 1))
        get(client)
        self.assertEqual(age(get(client)), 1)

    def test_corrected_age_beats_apparent_age(self):
        resp = ok("max-age=60", extra=[("Date", format_http_date(T0)), ("Age", "10")])
        client, _, _ = make((resp, 4))
        get(client)
        self.assertEqual(age(get(client)), 14)

    def test_invalid_age_and_date_ignored(self):
        resp = ok("max-age=60", extra=[("Date", "yesterday"), ("Age", "-5")])
        client, _, clock = make(resp)
        get(client)
        clock.advance(3)
        self.assertEqual(age(get(client)), 3)


# ---------------------------------------------------------------- storing


class Storing(unittest.TestCase):
    def test_storable_statuses(self):
        for status, stored in ((200, True), (203, True), (204, True), (301, True), (308, True),
                               (404, True), (410, True), (206, False), (302, False),
                               (307, False), (500, False)):
            with self.subTest(status=status):
                client, origin, _ = make(ok("max-age=60", b"s", status=status))
                get(client)
                self.assertEqual(client.stats.stores, int(stored))
                if stored:
                    r = get(client)
                    self.assertEqual((xcache(r), r.status), ("HIT", status))

    def test_no_store_on_response(self):
        client, origin, _ = make(ok("max-age=60, no-store"), ok("max-age=60"))
        get(client)
        get(client)
        self.assertEqual(len(origin.seen), 2)

    def test_request_no_store_bypasses_cache(self):
        client, origin, _ = make(ok("max-age=60", b"old"), ok("max-age=60", b"new"))
        get(client)
        r = get(client, headers={"Cache-Control": "no-store"})
        self.assertEqual((xcache(r), r.body), ("MISS", b"new"))
        r = get(client)
        self.assertEqual((xcache(r), r.body), ("HIT", b"old"))
        self.assertEqual(client.stats.stores, 1)

    def test_vary_star_not_stored(self):
        client, origin, _ = make(ok("max-age=60", extra=[("Vary", "Accept, *")]), ok(None, b"2"))
        get(client)
        self.assertEqual(client.stats.stores, 0)
        self.assertEqual(get(client).body, b"2")

    def test_zero_lifetime_needs_validator(self):
        client, origin, _ = make(ok("max-age=0"))
        get(client)
        self.assertEqual(client.stats.stores, 0)
        client, origin, _ = make(ok("max-age=0", extra=[("Last-Modified", "lm-1")]),
                                 Response(304))
        get(client)
        self.assertEqual(client.stats.stores, 1)
        r = get(client)
        self.assertEqual(xcache(r), "REVALIDATED")
        self.assertEqual(origin.seen[1].headers.get("If-Modified-Since"), "lm-1")
        self.assertNotIn("If-None-Match", origin.seen[1].headers)


# ---------------------------------------------------------------- request directives


class RequestDirectives(unittest.TestCase):
    def stored(self, cc, wait, *more):
        client, origin, clock = make(ok(cc, b"old"), *more)
        get(client)
        clock.advance(wait)
        return client, origin

    def test_request_max_age(self):
        client, origin = self.stored("max-age=100", 30, ok(None, b"new"))
        self.assertEqual(xcache(get(client, headers={"Cache-Control": "max-age=30"})), "HIT")
        r = get(client, headers={"Cache-Control": "max-age=29"})
        self.assertEqual((xcache(r), r.body), ("MISS", b"new"))

    def test_request_max_age_invalid_is_zero(self):
        client, origin = self.stored("max-age=100", 0, ok(None, b"new"))
        self.assertEqual(xcache(get(client, headers={"Cache-Control": "max-age=x"})), "HIT")
        client, origin = self.stored("max-age=100", 1, ok(None, b"new"))
        self.assertEqual(get(client, headers={"Cache-Control": "max-age=x"}).body, b"new")

    def test_min_fresh(self):
        client, origin = self.stored("max-age=100", 80, ok(None, b"new"))
        self.assertEqual(xcache(get(client, headers={"Cache-Control": "min-fresh=20"})), "HIT")
        self.assertEqual(get(client, headers={"Cache-Control": "min-fresh=21"}).body, b"new")

    def test_max_stale(self):
        client, origin = self.stored("max-age=10", 15, ok(None, b"new"))
        r = get(client, headers={"Cache-Control": "max-stale"})
        self.assertEqual((xcache(r), age(r), r.body), ("STALE", 15, b"old"))
        self.assertEqual(xcache(get(client, headers={"Cache-Control": "max-stale=5"})), "STALE")
        self.assertEqual(get(client, headers={"Cache-Control": "max-stale=4"}).body, b"new")
        self.assertEqual(client.stats.stale, 2)

    def test_max_stale_invalid_is_zero(self):
        client, origin = self.stored("max-age=10", 10, ok(None, b"new"))
        self.assertEqual(xcache(get(client, headers={"Cache-Control": "max-stale=x"})), "STALE")
        client, origin = self.stored("max-age=10", 11, ok(None, b"new"))
        self.assertEqual(get(client, headers={"Cache-Control": "max-stale=x"}).body, b"new")

    def test_must_revalidate_blocks_max_stale(self):
        client, origin = self.stored("max-age=10, must-revalidate", 15, ok(None, b"new"))
        self.assertEqual(get(client, headers={"Cache-Control": "max-stale"}).body, b"new")

    def test_must_revalidate_irrelevant_when_fresh(self):
        client, origin = self.stored("max-age=10, must-revalidate", 5)
        self.assertEqual(xcache(get(client)), "HIT")

    def test_max_age_applies_to_stale_too(self):
        client, origin = self.stored("max-age=10", 15, ok(None, b"new"))
        r = get(client, headers={"Cache-Control": "max-stale, max-age=14"})
        self.assertEqual(r.body, b"new")

    def test_only_if_cached(self):
        client, origin, clock = make(ok("max-age=10", b"old"))
        r = get(client, headers={"Cache-Control": "only-if-cached"})
        self.assertEqual((r.status, r.body, len(r.headers), xcache(r)), (504, b"", 1, "MISS"))
        self.assertEqual(origin.seen, [])
        get(client)
        self.assertEqual(xcache(get(client, headers={"Cache-Control": "only-if-cached"})), "HIT")
        clock.advance(20)
        self.assertEqual(get(client, headers={"Cache-Control": "only-if-cached"}).status, 504)
        r = get(client, headers={"Cache-Control": "only-if-cached, max-stale"})
        self.assertEqual((xcache(r), r.body), ("STALE", b"old"))
        self.assertEqual(len(origin.seen), 1)
        self.assertEqual(client.stats.misses, 3)


# ---------------------------------------------------------------- no-cache and validation


class Validation(unittest.TestCase):
    def test_request_no_cache_validates_fresh_entry(self):
        stored = ok("max-age=100", b"old", extra=[("ETag", '"v1"'),
                                                 ("Last-Modified", "Mon, 01 Jan 2024 00:00:00 GMT")])
        client, origin, _ = make(stored, Response(304, [("ETag", '"v1"')]))
        get(client)
        request = Request("GET", URL, {"Cache-Control": "no-cache"})
        r = client.send(request)
        self.assertEqual((xcache(r), r.body), ("REVALIDATED", b"old"))
        sent = origin.seen[1].headers
        self.assertEqual(sent.get_all("If-None-Match"), ['"v1"'])
        self.assertEqual(sent.get_all("If-Modified-Since"), ["Mon, 01 Jan 2024 00:00:00 GMT"])
        self.assertEqual(sent.get("Cache-Control"), "no-cache")
        self.assertNotIn("If-None-Match", request.headers)
        self.assertNotIn("If-Modified-Since", request.headers)

    def test_response_no_cache_with_value_validates(self):
        stored = ok('max-age=100, no-cache="Set-Cookie"', b"old", extra=[("ETag", "W/\"a\"")])
        client, origin, _ = make(stored, Response(304), Response(304))
        get(client)
        self.assertEqual(xcache(get(client)), "REVALIDATED")
        self.assertEqual(xcache(get(client)), "REVALIDATED")
        self.assertEqual(origin.seen[2].headers.get("If-None-Match"), 'W/"a"')
        self.assertEqual(client.stats.revalidated, 2)

    def test_stale_without_validators_refetches_unconditionally(self):
        client, origin, clock = make(ok("max-age=10", b"old"), ok("max-age=10", b"new"))
        get(client)
        clock.advance(10)
        r = get(client)
        self.assertEqual((xcache(r), r.body), ("MISS", b"new"))
        self.assertNotIn("If-None-Match", origin.seen[1].headers)
        self.assertNotIn("If-Modified-Since", origin.seen[1].headers)
        self.assertEqual(xcache(get(client)), "HIT")

    def test_304_merges_headers(self):
        stored = Response(200, [("Content-Type", "text/plain"), ("Content-Length", "3"),
                                ("ETag", '"v1"'), ("Cache-Control", "max-age=10"),
                                ("X-Old", "a"), ("X-Multi", "1")], b"old")
        not_modified = Response(304, [("cache-control", "max-age=100"), ("X-New", "b"),
                                      ("x-multi", "2"), ("X-Multi", "3"),
                                      ("Content-Length", "0"), ("ETag", '"v1"')])
        client, origin, clock = make(stored, not_modified)
        get(client)
        clock.advance(50)
        r = get(client)
        self.assertEqual((r.status, r.body, xcache(r)), (200, b"old", "REVALIDATED"))
        h = r.headers
        self.assertEqual(h.get_all("Content-Type"), ["text/plain"])
        self.assertEqual(h.get_all("Content-Length"), ["3"])
        self.assertEqual(h.get_all("Cache-Control"), ["max-age=100"])
        self.assertEqual(h.get_all("X-Old"), ["a"])
        self.assertEqual(h.get_all("X-New"), ["b"])
        self.assertEqual(h.get_all("X-Multi"), ["2", "3"])
        self.assertEqual(age(r), 0)
        clock.advance(99)
        r = get(client)
        self.assertEqual((xcache(r), age(r), r.headers.get("X-New")), ("HIT", 99, "b"))
        self.assertEqual(client.stats.stores, 1)

    def test_304_keeps_stored_status(self):
        stored = ok("max-age=1", b"gone", status=404, extra=[("ETag", "e")])
        client, origin, clock = make(stored, Response(304))
        get(client)
        clock.advance(1)
        r = get(client)
        self.assertEqual((r.status, r.body, xcache(r)), (404, b"gone", "REVALIDATED"))

    def test_304_age_uses_its_own_date_and_age(self):
        stored = ok("max-age=10", b"old", extra=[("Date", format_http_date(T0)), ("ETag", "e")])
        client, origin, clock = make(stored, (Response(304, [("Age", "7")]), 2))
        get(client)
        clock.advance(50)
        r = get(client)
        self.assertEqual((xcache(r), age(r)), ("REVALIDATED", 9))
        self.assertEqual(xcache(get(client)), "HIT")

    def test_etag_mismatch_refetches(self):
        stored = ok("max-age=10", b"old", extra=[("ETag", '"v1"')])
        client, origin, clock = make(stored, Response(304, [("ETag", '"v2"')]),
                                     ok("max-age=10", b"new", extra=[("ETag", '"v2"')]))
        get(client)
        clock.advance(10)
        r = get(client)
        self.assertEqual((xcache(r), r.body), ("MISS", b"new"))
        self.assertEqual(len(origin.seen), 3)
        self.assertNotIn("If-None-Match", origin.seen[2].headers)
        self.assertEqual(xcache(get(client)), "HIT")
        self.assertEqual(client.stats.stores, 2)

    def test_304_without_etag_applies(self):
        stored = ok("max-age=10", b"old", extra=[("ETag", '"v1"')])
        client, origin, clock = make(stored, Response(304, [("Cache-Control", "max-age=20")]))
        get(client)
        clock.advance(10)
        self.assertEqual(get(client).body, b"old")
        self.assertEqual(len(origin.seen), 2)

    def test_error_serves_stale(self):
        stored = ok("max-age=10", b"old", extra=[("ETag", "e")])
        client, origin, clock = make(stored, (Response(503, {}, b"down"), 3),
                                     Response(502, {}, b"down"))
        get(client)
        clock.advance(20)
        r = get(client)
        self.assertEqual((xcache(r), r.status, r.body, age(r)), ("STALE", 200, b"old", 23))
        r = get(client)
        self.assertEqual((xcache(r), r.body), ("STALE", b"old"))
        self.assertEqual(origin.seen[2].headers.get("If-None-Match"), "e")
        self.assertEqual(client.stats.stale, 2)

    def test_error_without_validators_serves_stale(self):
        client, origin, clock = make(ok("max-age=10", b"old"), Response(500))
        get(client)
        clock.advance(20)
        self.assertEqual(get(client).body, b"old")

    def test_error_returned_when_forbidden(self):
        cases = (("max-age=10, must-revalidate", None), ("max-age=10, no-cache", None),
                 ("max-age=10", "no-cache"))
        for response_cc, request_cc in cases:
            with self.subTest(response=response_cc, request=request_cc):
                stored = ok(response_cc, b"old", extra=[("ETag", "e")])
                client, origin, clock = make(stored, Response(504, {}, b"err"),
                                             Response(304))
                get(client)
                clock.advance(20)
                headers = {"Cache-Control": request_cc} if request_cc else None
                r = get(client, headers=headers)
                self.assertEqual((xcache(r), r.status, r.body), ("MISS", 504, b"err"))
                self.assertEqual(xcache(get(client)), "REVALIDATED")

    def test_other_response_replaces_and_may_drop(self):
        stored = ok("max-age=10", b"old", extra=[("ETag", "e")])
        client, origin, clock = make(stored, Response(404, {}, b"nf"), ok(None, b"again"))
        get(client)
        clock.advance(10)
        r = get(client)
        self.assertEqual((xcache(r), r.status), ("MISS", 404))
        r = get(client)
        self.assertEqual(r.body, b"again")
        self.assertNotIn("If-None-Match", origin.seen[2].headers)

    def test_no_store_answer_drops_variant(self):
        stored = ok("max-age=10", b"old", extra=[("ETag", "e")])
        client, origin, clock = make(stored, ok("no-store", b"secret"), ok(None, b"third"))
        get(client)
        clock.advance(10)
        self.assertEqual(get(client).body, b"secret")
        self.assertEqual(get(client).body, b"third")
        self.assertNotIn("If-None-Match", origin.seen[2].headers)


# ---------------------------------------------------------------- Vary


class VaryVariants(unittest.TestCase):
    def test_variants_by_language(self):
        en = ok("max-age=60", b"en", extra=[("Vary", "Accept-Language")])
        fr = ok("max-age=60", b"fr", extra=[("Vary", "Accept-Language")])
        client, origin, _ = make(en, fr)
        get(client, headers={"Accept-Language": "en"})
        r = get(client, headers={"Accept-Language": "fr"})
        self.assertEqual((xcache(r), r.body), ("MISS", b"fr"))
        self.assertEqual(get(client, headers={"accept-language": "en"}).body, b"en")
        self.assertEqual(get(client, headers={"ACCEPT-LANGUAGE": "fr"}).body, b"fr")
        self.assertEqual(client.stats.stores, 2)
        self.assertEqual(client.stats.hits, 2)

    def test_selection_values(self):
        stored = ok("max-age=60", b"v", extra=[("vary", "accept-encoding")])
        client, origin, _ = make(stored, ok(None, b"other"), ok(None, b"other"),
                                 ok(None, b"other"))
        get(client, headers=[("Accept-Encoding", "gzip, br")])
        r = get(client, headers=[("Accept-Encoding", " gzip"), ("Accept-Encoding", "br ")])
        self.assertEqual(xcache(r), "HIT")
        self.assertEqual(get(client, headers=[("Accept-Encoding", "GZIP, br")]).body, b"other")
        self.assertEqual(get(client, headers=[("Accept-Encoding", "gzip,br")]).body, b"other")
        self.assertEqual(get(client).body, b"other")

    def test_absent_differs_from_empty(self):
        stored = ok("max-age=60", b"v", extra=[("Vary", "X-Flag")])
        client, origin, _ = make(stored, ok(None, b"other"))
        get(client)
        self.assertEqual(get(client, headers={"X-Flag": ""}).body, b"other")
        self.assertEqual(xcache(get(client)), "HIT")

    def test_several_vary_fields(self):
        stored = ok("max-age=60", b"v", extra=[("Vary", "X-A"), ("Vary", "X-B")])
        client, origin, _ = make(stored, ok(None, b"other"))
        get(client, headers={"X-A": "1", "X-B": "1", "X-C": "1"})
        self.assertEqual(xcache(get(client, headers={"X-A": "1", "X-B": "1", "X-C": "2"})), "HIT")
        self.assertEqual(get(client, headers={"X-A": "1", "X-B": "2"}).body, b"other")

    def test_newest_matching_variant_wins_and_store_removes_matches(self):
        v1 = ok("max-age=10", b"v1", extra=[("Vary", "X-A")])
        v2 = ok("max-age=60", b"v2", extra=[("Vary", "X-B")])
        v3 = ok("max-age=60", b"v3", extra=[("Vary", "X-B")])
        client, origin, clock = make(v1, v2, v3, ok(None, b"fresh"))
        get(client, headers={"X-A": "1", "X-B": "1"})                 # stores v1
        get(client, headers={"X-A": "2", "X-B": "1"})                 # v1 does not match: v2
        r = get(client, headers={"X-A": "1", "X-B": "1"})             # both match: newest
        self.assertEqual((xcache(r), r.body), ("HIT", b"v2"))
        clock.advance(5)
        r = get(client, headers={"X-A": "1", "X-B": "1", "Cache-Control": "no-cache"})
        self.assertEqual(r.body, b"v3")                               # v3 replaces v2 and v1
        r = get(client, headers={"X-A": "1", "X-B": "2"})
        self.assertEqual((xcache(r), r.body), ("MISS", b"fresh"))     # v1 was removed


# ---------------------------------------------------------------- invalidation


class Invalidation(unittest.TestCase):
    def prime(self, urls, *more):
        responses = [ok("max-age=600", f"old {u}".encode()) for u in urls]
        client, origin, clock = make(*responses, *more)
        for u in urls:
            get(client, u)
        return client, origin

    def assert_cached(self, client, url, cached):
        before = client.stats.hits
        client.send(Request("GET", url, {"Cache-Control": "only-if-cached"}))
        self.assertEqual(client.stats.hits - before, int(cached), url)

    def test_unsafe_success_invalidates(self):
        for method, status in (("POST", 201), ("PUT", 200), ("DELETE", 204), ("PATCH", 399),
                               ("PURGE", 303)):
            with self.subTest(method=method):
                client, _ = self.prime([URL], Response(status))
                r = client.send(Request(method, "HTTP://Example.com:80/a#x"))
                self.assertEqual(xcache(r), "MISS")
                self.assert_cached(client, URL, False)

    def test_unsafe_failure_keeps(self):
        for status in (400, 404, 500, 101):
            with self.subTest(status=status):
                client, _ = self.prime([URL], Response(status))
                client.send(Request("POST", URL))
                self.assert_cached(client, URL, True)

    def test_safe_methods_keep(self):
        for method in ("HEAD", "OPTIONS", "TRACE"):
            with self.subTest(method=method):
                client, _ = self.prime([URL], Response(200, {"Location": "/b"}))
                r = client.send(Request(method, URL))
                self.assertEqual(xcache(r), "MISS")
                self.assert_cached(client, URL, True)

    def test_invalidates_all_variants(self):
        en = ok("max-age=60", b"en", extra=[("Vary", "Accept-Language")])
        fr = ok("max-age=60", b"fr", extra=[("Vary", "Accept-Language")])
        client, _, _ = make(en, fr, Response(200))
        get(client, headers={"Accept-Language": "en"})
        get(client, headers={"Accept-Language": "fr"})
        client.send(Request("POST", URL))
        for lang in ("en", "fr"):
            r = client.send(Request("GET", URL, {"Accept-Language": lang,
                                                 "Cache-Control": "only-if-cached"}))
            self.assertEqual(r.status, 504)

    def test_location_and_content_location(self):
        urls = ["http://example.com/b?x=1", "http://example.com/c", "http://other.com/d",
                "https://example.com/e", "http://example.com/f"]
        cases = [
            ({"Location": "/b?x=1", "Content-Location": "HTTP://EXAMPLE.com:80/c"},
             {urls[0]: False, urls[1]: False, urls[2]: True, urls[3]: True, urls[4]: True}),
            ({"Location": "http://other.com/d", "Content-Location": "https://example.com/e"},
             {u: True for u in urls}),
            ({"Location": "f", "Content-Location": "//example.com/f"}, {u: True for u in urls}),
            ({"Location": "http://example.com/f#top"},
             {urls[0]: True, urls[1]: True, urls[2]: True, urls[3]: True, urls[4]: False}),
        ]
        for headers, expected in cases:
            with self.subTest(headers=headers):
                client, _ = self.prime(urls, Response(201, headers))
                client.send(Request("POST", "http://example.com/form"))
                for u, cached in expected.items():
                    self.assert_cached(client, u, cached)

    def test_only_first_location_value(self):
        urls = ["http://example.com/b", "http://example.com/c"]
        client, _ = self.prime(urls, Response(200, [("Location", "/b"), ("Location", "/c")]))
        client.send(Request("PUT", URL))
        self.assert_cached(client, urls[0], False)
        self.assert_cached(client, urls[1], True)

    def test_non_default_port(self):
        urls = ["http://example.com:8080/b", "http://example.com/b"]
        client, _ = self.prime(urls, Response(200, {"Location": "/b"}))
        client.send(Request("POST", "http://example.com:8080/a"))
        self.assert_cached(client, urls[0], False)
        self.assert_cached(client, urls[1], True)


# ---------------------------------------------------------------- stats


class Stats(unittest.TestCase):
    def test_each_send_counted_once(self):
        stored = ok("max-age=10", b"old", extra=[("ETag", "e")])
        client, origin, clock = make(stored, Response(304), Response(503), Response(200))
        get(client)                                                     # miss, store
        get(client)                                                     # hit
        clock.advance(10)
        get(client)                                                     # revalidated
        clock.advance(10)
        get(client)                                                     # stale (503)
        get(client, headers={"Cache-Control": "only-if-cached"})        # stale entry: 504 miss
        client.send(Request("HEAD", URL))                               # miss
        s = client.stats
        self.assertEqual((s.hits, s.stale, s.revalidated, s.misses, s.stores), (1, 1, 1, 3, 1))


if __name__ == "__main__":
    unittest.main()
