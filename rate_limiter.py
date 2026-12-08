"""Fixed-window rate limiter: at most `limit` requests per client per window."""
import time

from dsa.hash_map import HashMap


class _Window:
    def __init__(self, started):
        self.started = started
        self.count = 0


class RateLimiter:
    def __init__(self, limit, seconds):
        self.limit = limit
        self.seconds = seconds
        self.windows = HashMap()

    def allow(self, client):
        current = time.monotonic()
        window = self.windows.get(client)
        if window is None or current - window.started >= self.seconds:
            window = _Window(current)
            self.windows.put(client, window)
        window.count += 1
        return window.count <= self.limit
