"""Dynamic array.

A fixed-size memory block ([None] * capacity) plus a size counter. When the
block is full we make a block twice as big and copy every slot by hand.
push is O(1) on average, get/set are O(1), insert_at/remove_at are O(n).
"""


class Array:
    def __init__(self, capacity=4):
        if capacity < 1:
            capacity = 1
        self.capacity = capacity
        self.block = [None] * capacity
        self.size = 0

    def _grow(self):
        bigger = [None] * (self.capacity * 2)
        i = 0
        while i < self.size:
            bigger[i] = self.block[i]
            i += 1
        self.block = bigger
        self.capacity = self.capacity * 2

    def push(self, value):
        if self.size == self.capacity:
            self._grow()
        self.block[self.size] = value
        self.size += 1

    def get(self, index):
        if index < 0 or index >= self.size:
            raise IndexError("array index out of range")
        return self.block[index]

    def insert_at(self, index, value):
        if self.size == self.capacity:
            self._grow()
        i = self.size
        while i > index:
            self.block[i] = self.block[i - 1]
            i -= 1
        self.block[index] = value
        self.size += 1

    def remove_at(self, index):
        value = self.get(index)
        i = index
        while i < self.size - 1:
            self.block[i] = self.block[i + 1]
            i += 1
        self.size -= 1
        self.block[self.size] = None
        return value

    def __iter__(self):
        i = 0
        while i < self.size:
            yield self.block[i]
            i += 1
