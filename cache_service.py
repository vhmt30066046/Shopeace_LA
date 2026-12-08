"""In-memory cache (cache-aside) on our HashMap.

get_or_load: HIT -> return at once. MISS -> call the loader (database), store
the result, return it. Entries expire after a time limit, and when the cache is
full the oldest key (kept in a Queue) is thrown out.
"""
import time

from dsa.hash_map import HashMap
from dsa.queue import Queue


class _Entry:
    def __init__(self, value, expires_at):
        self.value = value
        self.expires_at = expires_at


class CacheService:
    def __init__(self, capacity=2000, seconds=300):
        self.capacity = capacity
        self.seconds = seconds
        self.entries = HashMap(256)
        self.order = Queue()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        entry = self.entries.get(key)
        if entry is not None and entry.expires_at > time.time():
            self.hits += 1
            return entry.value
        if entry is not None:
            self.invalidate(key)
        self.misses += 1
        return None

    def put(self, key, value):
        if not self.entries.has(key):
            self.order.enqueue(key)
        self.entries.put(key, _Entry(value, time.time() + self.seconds))
        while self.entries.size > self.capacity:
            self.entries.remove(self.order.dequeue())

    def invalidate(self, key):
        if self.entries.remove(key):
            self.order.remove(key)

    def get_or_load(self, key, loader):
        value = self.get(key)
        if value is None:
            value = loader()
            if value is not None:
                self.put(key, value)
        return value
