"""Recommendation and Trending (Graph + Max Heap).

The dataset has no "units sold", so popularity is estimated:
    rating_count * 3 + comment_count + liked_count + 50 * units sold in this app

Best seller: push every product into a Max Heap and pop the top ones.
You may like this: start at products the user touched, walk to their brand,
shop and category hubs in the Graph, and give points to the products found.
"""
from dsa.array import Array
from dsa.graph import Graph
from dsa.hash_map import HashMap
from dsa.max_heap import MaxHeap

_PER_HUB = 200  # look at most this many products per hub


class Recommender:
    def __init__(self, catalog, sold):
        self.catalog = catalog
        self.sold = sold
        self.graph = Graph()
        # Add popular products first so each hub lists its best items first.
        heap = MaxHeap()
        for product in catalog.products:
            heap.push(self.popularity(product), product)
        while heap.size > 0:
            self.link(heap.pop())

    def popularity(self, product):
        return (product.rating_count * 3 + product.comment_count + product.liked_count
                + 50 * self.sold.get(product.item_id, 0))

    def link(self, product):
        node = "item:" + product.item_id
        if product.brand != "":
            self.graph.add_edge(node, "brand:" + product.brand)
        if product.shop_id != "":
            self.graph.add_edge(node, "shop:" + product.shop_id)
        self.graph.add_edge(node, "cat:" + product.category_name)

    def best_sellers(self, count):
        heap = MaxHeap()
        for product in self.catalog.products:
            if product.active == 1:
                heap.push(self.popularity(product), product)
        result = Array(count)
        while result.size < count and heap.size > 0:
            result.push(heap.pop())
        return result

    def recommend(self, seed_ids, count):
        seeds = HashMap()
        for item_id in seed_ids:
            if self.catalog.lookup(item_id) is not None:
                seeds.put(item_id, True)
        scores = HashMap(256)
        for seed in seeds.entries():
            for hub in self.graph.neighbours("item:" + seed.key):
                weight = 1
                if hub[0] == "b":
                    weight = 3
                elif hub[0] == "s":
                    weight = 2
                looked = 0
                for node in self.graph.neighbours(hub):
                    if looked == _PER_HUB:
                        break
                    looked += 1
                    item_id = node[5:]  # drop "item:"
                    if not seeds.has(item_id):
                        scores.put(item_id, scores.get(item_id, 0) + weight)

        heap = MaxHeap()
        for entry in scores.entries():
            product = self.catalog.lookup(entry.key)
            if product.active == 1:
                # graph score first, rating breaks ties
                heap.push(entry.value * 10 + product.rating_avg, product)
        result = Array(count)
        while result.size < count and heap.size > 0:
            result.push(heap.pop())
        if result.size < count:
            self._fill_with_top_rated(result, seeds, count)
        return result

    def _fill_with_top_rated(self, result, seeds, count):
        """New users have no history: show well rated items with 20+ ratings."""
        chosen = HashMap()
        for product in result:
            chosen.put(product.item_id, True)
        for needed_ratings in (20, 0):
            for product in self.catalog.rating_index:
                if result.size == count:
                    return
                if (product.active == 1 and product.rating_count >= needed_ratings
                        and not chosen.has(product.item_id)
                        and not seeds.has(product.item_id)):
                    chosen.put(product.item_id, True)
                    result.push(product)
