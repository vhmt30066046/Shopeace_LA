"""Hash map with separate chaining.

Each bucket is a linked list of nodes. The hash of a text key is the classic
polynomial hash h = h * 31 + char_code. When there are more than 3 entries per
4 buckets we double the buckets and re-place every node.
Average put/get/remove is O(1).
"""


class _Node:
    def __init__(self, key, value, next_node):
        self.key = key
        self.value = value
        self.next = next_node


def hash_key(key):
    if isinstance(key, int):
        return key & 0x7FFFFFFF
    h = 0
    for ch in key:
        h = (h * 31 + ord(ch)) & 0x7FFFFFFF
    return h


class HashMap:
    def __init__(self, capacity=8):
        self.capacity = capacity
        self.buckets = [None] * capacity
        self.size = 0

    def _find(self, key):
        node = self.buckets[hash_key(key) % self.capacity]
        while node is not None:
            if node.key == key:
                return node
            node = node.next
        return None

    def put(self, key, value):
        node = self._find(key)
        if node is not None:
            node.value = value
            return
        index = hash_key(key) % self.capacity
        self.buckets[index] = _Node(key, value, self.buckets[index])
        self.size += 1
        if self.size * 4 > self.capacity * 3:
            self._resize()

    def get(self, key, default=None):
        node = self._find(key)
        if node is None:
            return default
        return node.value

    def has(self, key):
        return self._find(key) is not None

    def remove(self, key):
        index = hash_key(key) % self.capacity
        node = self.buckets[index]
        previous = None
        while node is not None:
            if node.key == key:
                if previous is None:
                    self.buckets[index] = node.next
                else:
                    previous.next = node.next
                self.size -= 1
                return True
            previous = node
            node = node.next
        return False

    def entries(self):
        """Yield every node (node.key, node.value)."""
        i = 0
        while i < self.capacity:
            node = self.buckets[i]
            while node is not None:
                yield node
                node = node.next
            i += 1

    def _resize(self):
        old_buckets = self.buckets
        old_capacity = self.capacity
        self.capacity = old_capacity * 2
        self.buckets = [None] * self.capacity
        i = 0
        while i < old_capacity:
            node = old_buckets[i]
            while node is not None:
                following = node.next
                index = hash_key(node.key) % self.capacity
                node.next = self.buckets[index]
                self.buckets[index] = node
                node = following
            i += 1
