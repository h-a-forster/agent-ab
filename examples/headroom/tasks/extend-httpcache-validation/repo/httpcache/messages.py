"""Request and response objects."""

from .headers import Headers


class Request:
    """An HTTP request. `method` is upper-cased; `headers` is always a `Headers`."""

    def __init__(self, method, url, headers=None, body=b""):
        if not isinstance(method, str) or not method:
            raise ValueError("method must be a non-empty string")
        if not isinstance(body, bytes):
            raise ValueError("body must be bytes")
        self.method = method.upper()
        self.url = url
        self.headers = Headers(headers)
        self.body = body

    def copy(self):
        return Request(self.method, self.url, self.headers.copy(), self.body)

    def __repr__(self):
        return f"Request({self.method!r}, {self.url!r})"


class Response:
    """An HTTP response. `status` is an int; `headers` is always a `Headers`."""

    def __init__(self, status, headers=None, body=b""):
        if not isinstance(status, int) or isinstance(status, bool) or not 100 <= status <= 599:
            raise ValueError(f"invalid status {status!r}")
        if not isinstance(body, bytes):
            raise ValueError("body must be bytes")
        self.status = status
        self.headers = Headers(headers)
        self.body = body

    def copy(self):
        return Response(self.status, self.headers.copy(), self.body)

    def __repr__(self):
        return f"Response({self.status}, {len(self.headers)} headers, {len(self.body)} bytes)"
