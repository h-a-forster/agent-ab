"""Freshness lifetime and age of stored responses (no heuristics)."""

from .cachecontrol import delta_seconds, parse_cache_control
from .dates import parse_http_date


def freshness_lifetime(response, response_time):
    directives = parse_cache_control(response.headers)
    if "max-age" in directives:
        seconds = delta_seconds(directives["max-age"])
        return seconds if seconds is not None else 0
    if "Expires" in response.headers:
        expires = parse_http_date(response.headers.get("Expires"))
        if expires is None:
            return 0
        date = parse_http_date(response.headers.get("Date"))
        if date is None:
            date = response_time
        return max(0, expires - date)
    return 0


def initial_age(response, request_time, response_time):
    age_value = delta_seconds(response.headers.get("Age"))
    if age_value is None:
        age_value = 0
    date_value = parse_http_date(response.headers.get("Date"))
    if date_value is None:
        date_value = response_time
    apparent_age = max(0, response_time - date_value)
    corrected_age_value = age_value + (response_time - request_time)
    return max(apparent_age, corrected_age_value)


def current_age(entry, now):
    return entry.initial_age + (now - entry.response_time)


def lifetime(entry):
    return freshness_lifetime(entry.response, entry.response_time)


def is_fresh(entry, now):
    return current_age(entry, now) < lifetime(entry)
