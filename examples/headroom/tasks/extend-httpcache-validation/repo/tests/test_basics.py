import unittest

from httpcache import (CachingClient, FakeClock, Headers, Request, Response, format_http_date,
                       normalize_url, parse_cache_control, parse_http_date)


class Origin:
    """A fake transport that returns queued responses and records the requests it saw."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.seen = []

    def __call__(self, request):
        self.seen.append(request)
        return self.responses.pop(0)


class HeadersTest(unittest.TestCase):
    def test_case_insensitive_and_ordered(self):
        h = Headers([("Content-Type", "text/plain"), ("X-A", "1"), ("x-a", "2")])
        self.assertEqual(h.get("content-type"), "text/plain")
        self.assertEqual(h.get_all("X-a"), ["1", "2"])
        h.set("X-A", "3")
        self.assertEqual(h.items(), [("Content-Type", "text/plain"), ("X-A", "3")])


class ParsingTest(unittest.TestCase):
    def test_cache_control(self):
        h = Headers([("Cache-Control", 'Max-Age=60, no-cache="Set-Cookie"'),
                     ("Cache-Control", "max-age=5, private")])
        self.assertEqual(parse_cache_control(h),
                         {"max-age": "60", "no-cache": "Set-Cookie", "private": None})

    def test_dates(self):
        self.assertEqual(parse_http_date("Sun, 06 Nov 1994 08:49:37 GMT"), 784111777)
        self.assertEqual(format_http_date(784111777), "Sun, 06 Nov 1994 08:49:37 GMT")
        self.assertIsNone(parse_http_date("Sunday, 06-Nov-94 08:49:37 GMT"))

    def test_normalize_url(self):
        self.assertEqual(normalize_url("HTTP://Example.COM:80#x"), "http://example.com/")


class ClientTest(unittest.TestCase):
    def test_hit_after_miss(self):
        clock = FakeClock(1000)
        origin = Origin(Response(200, {"Cache-Control": "max-age=60"}, b"hello"))
        client = CachingClient(origin, clock)
        first = client.send(Request("GET", "http://example.com/a"))
        self.assertEqual(first.headers.get("X-Cache"), "MISS")
        clock.advance(59)
        second = client.send(Request("GET", "http://example.com/a"))
        self.assertEqual(second.headers.get("X-Cache"), "HIT")
        self.assertEqual(second.headers.get("Age"), "59")
        self.assertEqual(second.body, b"hello")
        self.assertEqual(len(origin.seen), 1)

    def test_expires_after_max_age(self):
        clock = FakeClock(1000)
        origin = Origin(Response(200, {"Cache-Control": "max-age=60"}, b"1"),
                        Response(200, {}, b"2"))
        client = CachingClient(origin, clock)
        client.send(Request("GET", "http://example.com/a"))
        clock.advance(60)
        self.assertEqual(client.send(Request("GET", "http://example.com/a")).body, b"2")

    def test_post_not_cached(self):
        clock = FakeClock(1000)
        origin = Origin(Response(200, {"Cache-Control": "max-age=60"}),
                        Response(200, {"Cache-Control": "max-age=60"}))
        client = CachingClient(origin, clock)
        client.send(Request("POST", "http://example.com/a"))
        client.send(Request("POST", "http://example.com/a"))
        self.assertEqual(len(origin.seen), 2)
        self.assertEqual(client.stats.misses, 2)


if __name__ == "__main__":
    unittest.main()
