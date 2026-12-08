"""Max heap stored in an array: parent of i is (i-1)//2, children 2i+1, 2i+2.

The biggest priority is always at index 0. push and pop are O(log n), so the
top k of n products costs O(n log n) to build and O(k log n) to read.
"""
from dsa.array import Array


class _Entry:
    def __init__(self, priority, value):
        self.priority = priority
        self.value = value


class MaxHeap:
    def __init__(self):
        self.items = Array()
        self.size = 0

    def push(self, priority, value):
        self.items.push(_Entry(priority, value))
        self.size += 1
        self._sift_up(self.items.size - 1)

    def pop(self):
        """Remove and return the value with the highest priority (or None)."""
        count = self.items.size
        if count == 0:
            return None
        block = self.items.block
        top = block[0]
        last = self.items.remove_at(count - 1)
        self.size -= 1
        if self.items.size > 0:
            self.items.block[0] = last
            self._sift_down(0)
        return top.value

    def _sift_up(self, index):
        block = self.items.block
        while index > 0:
            parent = (index - 1) // 2
            if block[index].priority <= block[parent].priority:
                return
            block[index], block[parent] = block[parent], block[index]
            index = parent

    def _sift_down(self, index):
        block = self.items.block
        count = self.items.size
        while True:
            biggest = index
            left = 2 * index + 1
            right = left + 1
            if left < count and block[left].priority > block[biggest].priority:
                biggest = left
            if right < count and block[right].priority > block[biggest].priority:
                biggest = right
            if biggest == index:
                return
            block[index], block[biggest] = block[biggest], block[index]
            index = biggest
