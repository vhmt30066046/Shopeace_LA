"""Hand-written string helpers (no len/split/join/lower/find)."""
from dsa.array import Array


def text_length(text):
    count = 0
    for _ in text:
        count += 1
    return count


class TextBuilder:
    """Collect pieces, then join them pairwise (like merge sort) in O(n log n)."""

    def __init__(self):
        self.pieces = Array()

    def add(self, piece):
        self.pieces.push(piece)

    def build(self):
        current = self.pieces
        while current.size > 1:
            joined = Array(current.size // 2 + 1)
            i = 0
            while i + 1 < current.size:
                joined.push(current.block[i] + current.block[i + 1])
                i += 2
            if i < current.size:
                joined.push(current.block[i])
            current = joined
        if current.size == 0:
            return ""
        return current.block[0]


def lower_char(ch):
    code = ord(ch)
    if code >= 65 and code <= 90:
        return chr(code + 32)
    return ch


def to_lower(text):
    builder = TextBuilder()
    for ch in text:
        builder.add(lower_char(ch))
    return builder.build()


def is_space(ch):
    return ch == " " or ch == "\t" or ch == "\n" or ch == "\r" or ch == "　"


def trim(text):
    end = text_length(text)
    start = 0
    while start < end and is_space(text[start]):
        start += 1
    while end > start and is_space(text[end - 1]):
        end -= 1
    return text[start:end]


def contains(text, size, pattern, pattern_size):
    """True if `pattern` occurs in `text`. Sizes are passed in so that callers
    can compute them once. O(size * pattern_size) worst case."""
    if pattern_size == 0:
        return True
    first = pattern[0]
    start = 0
    last_start = size - pattern_size
    while start <= last_start:
        if text[start] == first:
            offset = 1
            while offset < pattern_size and text[start + offset] == pattern[offset]:
                offset += 1
            if offset == pattern_size:
                return True
        start += 1
    return False


def has_text(text, pattern):
    return contains(text, text_length(text), pattern, text_length(pattern))


def starts_with(text, prefix):
    size = text_length(prefix)
    return text[0:size] == prefix


def split_by(text, separator):
    """Split on one character, keeping empty parts."""
    parts = Array()
    builder = TextBuilder()
    for ch in text:
        if ch == separator:
            parts.push(builder.build())
            builder = TextBuilder()
        else:
            builder.add(ch)
    parts.push(builder.build())
    return parts


def is_letter_or_digit(ch):
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9")
