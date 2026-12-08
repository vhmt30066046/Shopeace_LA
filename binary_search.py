"""Binary search on a sorted Array: halve the search window each step, O(log n).

lower_bound: first index whose key is >= target.
upper_bound: first index whose key is >  target.
Items in the price range [lo, hi] are exactly lower_bound(lo)..upper_bound(hi).
"""


def lower_bound(items, target, key_of):
    low = 0
    high = items.size
    while low < high:
        middle = (low + high) // 2
        if key_of(items.block[middle]) < target:
            low = middle + 1
        else:
            high = middle
    return low


def upper_bound(items, target, key_of):
    low = 0
    high = items.size
    while low < high:
        middle = (low + high) // 2
        if key_of(items.block[middle]) <= target:
            low = middle + 1
        else:
            high = middle
    return low


def insert_position(items, item, comes_before):
    """Where `item` belongs in an Array already sorted by `comes_before`."""
    low = 0
    high = items.size
    while low < high:
        middle = (low + high) // 2
        if comes_before(items.block[middle], item):
            low = middle + 1
        else:
            high = middle
    return low
