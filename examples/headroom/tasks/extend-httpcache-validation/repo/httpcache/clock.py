"""Clocks. Every time in the library is an int: seconds since the Unix epoch."""

import time


class SystemClock:
    def now(self):
        return int(time.time())


class FakeClock:
    """A manual clock for tests and simulations."""

    def __init__(self, start=0):
        self._now = int(start)

    def now(self):
        return self._now

    def advance(self, seconds):
        if seconds < 0:
            raise ValueError("a clock cannot go backwards")
        self._now += int(seconds)
        return self._now
