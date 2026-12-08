"""Undirected graph as an adjacency list: HashMap node -> Array of neighbours.

Products are not linked to each other directly (that would be n*n edges).
They link to shared "hub" nodes (category, shop, brand), so two products are
related when they are two steps apart.
"""
from dsa.array import Array
from dsa.hash_map import HashMap


class Graph:
    def __init__(self):
        self.adjacency = HashMap(1024)

    def _list_for(self, node):
        neighbours = self.adjacency.get(node)
        if neighbours is None:
            neighbours = Array(2)
            self.adjacency.put(node, neighbours)
        return neighbours

    def add_edge(self, first, second):
        self._list_for(first).push(second)
        self._list_for(second).push(first)

    def neighbours(self, node):
        found = self.adjacency.get(node)
        if found is None:
            return Array(1)
        return found
