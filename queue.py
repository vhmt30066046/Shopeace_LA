"""Queue (first in, first out) as a linked list with head and tail pointers.

Used for order fulfilment: the oldest paid order is processed first.
enqueue/dequeue are O(1), remove (cancelled order) is O(n).
"""
from dsa.array import Array


class _Node:
    def __init__(self, value):
        self.value = value
        self.next = None


class Queue:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def enqueue(self, value):
        node = _Node(value)
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self.size += 1

    def dequeue(self):
        if self.head is None:
            return None
        value = self.head.value
        self.head = self.head.next
        if self.head is None:
            self.tail = None
        self.size -= 1
        return value

    def peek(self):
        if self.head is None:
            return None
        return self.head.value

    def remove(self, value):
        previous = None
        node = self.head
        while node is not None:
            if node.value == value:
                if previous is None:
                    self.head = node.next
                else:
                    previous.next = node.next
                if node is self.tail:
                    self.tail = previous
                self.size -= 1
                return True
            previous = node
            node = node.next
        return False

    def to_array(self):
        result = Array()
        node = self.head
        while node is not None:
            result.push(node.value)
            node = node.next
        return result
