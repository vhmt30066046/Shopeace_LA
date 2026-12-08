"""Stack (last in, first out) as a linked list. Used for Undo. O(1) push/pop."""


class _Node:
    def __init__(self, value, below):
        self.value = value
        self.below = below


class Stack:
    def __init__(self):
        self.top = None
        self.size = 0

    def push(self, value):
        self.top = _Node(value, self.top)
        self.size += 1

    def pop(self):
        if self.top is None:
            return None
        value = self.top.value
        self.top = self.top.below
        self.size -= 1
        return value
