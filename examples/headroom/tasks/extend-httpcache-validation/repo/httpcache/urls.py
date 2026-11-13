"""URL normalisation for cache keys."""

from urllib.parse import urlsplit, urlunsplit

DEFAULT_PORTS = {"http": 80, "https": 443}


def _split(url):
    if not isinstance(url, str):
        raise ValueError("url must be a string")
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in DEFAULT_PORTS or not parts.hostname:
        raise ValueError(f"not an absolute http(s) URL: {url!r}")
    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError(f"bad port in {url!r}") from exc
    if port is None:
        port = DEFAULT_PORTS[scheme]
    return scheme, parts.hostname.lower(), port, parts


def origin(url):
    """`(scheme, host, port)` of an absolute http(s) URL, lower-cased, port filled in.

    Raises ValueError for anything that is not an absolute http or https URL.
    """
    scheme, host, port, _ = _split(url)
    return scheme, host, port


def normalize_url(url):
    """Canonical form used in cache keys.

    Scheme and host are lower-cased, the default port is dropped, an empty path
    becomes `/`, the fragment is removed; path and query are kept exactly. Userinfo
    is dropped. Raises ValueError like `origin`.
    """
    scheme, host, port, parts = _split(url)
    netloc = host if port == DEFAULT_PORTS[scheme] else f"{host}:{port}"
    if ":" in host:  # IPv6 literal
        netloc = f"[{host}]" if port == DEFAULT_PORTS[scheme] else f"[{host}]:{port}"
    return urlunsplit((scheme, netloc, parts.path or "/", parts.query, ""))


def cache_key(method, url):
    """The store key for a request: `(METHOD, normalize_url(url))`."""
    return method.upper(), normalize_url(url)
