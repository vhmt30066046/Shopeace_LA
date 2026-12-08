"""Compare the hand-written structures with Python's own (tests may use built-ins)."""
import json
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dsa.array import Array
from dsa.binary_search import lower_bound, upper_bound
from dsa.hash_map import HashMap
from dsa.json_tools import parse_json, to_json
from dsa.max_heap import MaxHeap
from dsa.merge_sort import merge_sort
from dsa.number_tools import float_to_text, parse_number, round2
from dsa.queue import Queue
from dsa.stack import Stack
from interface.api_gateway.http_tools import url_decode


def make(values):
    result = Array()
    for value in values:
        result.push(value)
    return result


class DsaTests(unittest.TestCase):
    def test_sort_and_search(self):
        for size in (0, 1, 2, 7, 500):
            values = [random.randint(0, 50) for _ in range(size)]
            ordered = merge_sort(make(values), lambda a, b: a < b)
            self.assertEqual(list(ordered), sorted(values))
            for target in (-1, 0, 25, 50, 99):
                self.assertEqual(lower_bound(ordered, target, lambda x: x),
                                 sum(1 for v in values if v < target))
                self.assertEqual(upper_bound(ordered, target, lambda x: x),
                                 sum(1 for v in values if v <= target))

    def test_hash_map(self):
        mine, real = HashMap(), {}
        for _ in range(3000):
            key = "k" + str(random.randint(0, 300))
            if random.random() < 0.3:
                self.assertEqual(mine.remove(key), real.pop(key, None) is not None)
            else:
                mine.put(key, len(real))
                real[key] = len(real)
        self.assertEqual({n.key: n.value for n in mine.entries()}, real)
        self.assertEqual(mine.size, len(real))

    def test_heap_stack_queue(self):
        values = [random.randint(0, 99) for _ in range(300)]
        heap, stack, queue = MaxHeap(), Stack(), Queue()
        for value in values:
            heap.push(value, value)
            stack.push(value)
            queue.enqueue(value)
        self.assertEqual([heap.pop() for _ in values], sorted(values, reverse=True))
        self.assertEqual([stack.pop() for _ in values], values[::-1])
        self.assertEqual([queue.dequeue() for _ in values], values)
        self.assertIsNone(heap.pop())

    def test_numbers(self):
        for text in ("0", "12", "-3.5", "1.5e5", "123456789012", "0.05"):
            self.assertAlmostEqual(parse_number(text), float(text))
        for text in ("", "nan", "abc", "1.2.3", "e5", "5e"):
            self.assertIsNone(parse_number(text))
        self.assertEqual((round2(2.344), round2(-2.346)), (2.34, -2.35))
        self.assertEqual(float_to_text(12.05), "12.05")

    def test_json_and_url(self):
        text = json.dumps({"a": [1, 2.5, True, None], "b": "中文 \"quote\" \n 😀"})
        self.assertEqual(json.loads(to_json(parse_json(text))), json.loads(text))
        self.assertEqual(url_decode("%E5%8F%B0%E5%8C%97+a%26b"), "台北 a&b")
        with self.assertRaises(ValueError):
            parse_json("{bad")


if __name__ == "__main__":
    unittest.main()
