"""Merge sort: split in half, sort each half, merge the two sorted halves.

O(n log n) in every case and stable (equal items keep their order).
`comes_before(a, b)` returns True when a must be placed before b.
"""
from dsa.array import Array


def merge_sort(items, comes_before):
    """Return a new sorted Array; `items` is not changed."""
    count = items.size
    result = Array(count)
    i = 0
    while i < count:
        result.push(items.block[i])
        i += 1
    spare = [None] * (count + 1)
    _sort(result.block, spare, 0, count, comes_before)
    return result


def _sort(data, spare, start, end, comes_before):
    if end - start < 2:
        return
    middle = (start + end) // 2
    _sort(data, spare, start, middle, comes_before)
    _sort(data, spare, middle, end, comes_before)
    left = start
    right = middle
    write = start
    while left < middle and right < end:
        if comes_before(data[right], data[left]):
            spare[write] = data[right]
            right += 1
        else:
            spare[write] = data[left]
            left += 1
        write += 1
    while left < middle:
        spare[write] = data[left]
        left += 1
        write += 1
    while right < end:
        spare[write] = data[right]
        right += 1
        write += 1
    i = start
    while i < end:
        data[i] = spare[i]
        i += 1
