"""Hand-written URL parsing."""
from dsa.array import Array
from dsa.hash_map import HashMap
from dsa.text_tools import TextBuilder, split_by

_HEX = "0123456789abcdefABCDEF"


def _hex_value(ch):
    position = 0
    for candidate in _HEX:
        if candidate == ch:
            return position if position < 16 else position - 6
        position += 1
    return -1


def url_decode(text):
    """Decode %XX and '+', then turn the UTF-8 bytes back into characters."""
    values = Array()
    escape = 0  # how many hex digits we are still waiting for
    high = 0
    for ch in text:
        if escape > 0:
            digit = _hex_value(ch)
            if digit < 0:
                escape = 0
                continue
            if escape == 2:
                high = digit
            else:
                values.push(high * 16 + digit)
            escape -= 1
        elif ch == "%":
            escape = 2
        elif ch == "+":
            values.push(32)
        else:
            values.push(ord(ch) & 255)

    out = TextBuilder()
    code = 0
    waiting = 0
    for byte in values:
        if waiting > 0 and byte & 0xC0 == 0x80:
            code = (code << 6) | (byte & 0x3F)
            waiting -= 1
            if waiting == 0 and code <= 0x10FFFF and not 0xD800 <= code <= 0xDFFF:
                out.add(chr(code))
            continue
        waiting = 0
        if byte < 128:
            out.add(chr(byte))
        elif byte & 0xE0 == 0xC0:
            code, waiting = byte & 0x1F, 1
        elif byte & 0xF0 == 0xE0:
            code, waiting = byte & 0x0F, 2
        elif byte & 0xF8 == 0xF0:
            code, waiting = byte & 0x07, 3
    return out.build()


def split_url(url):
    """'/a/b?x=1' -> (Array ['a', 'b'], HashMap {x: '1'})"""
    path = TextBuilder()
    query_text = TextBuilder()
    in_query = False
    for ch in url:
        if ch == "?" and not in_query:
            in_query = True
        elif in_query:
            query_text.add(ch)
        else:
            path.add(ch)
    segments = Array()
    for part in split_by(path.build(), "/"):
        if part != "":
            segments.push(url_decode(part))
    query = HashMap()
    for pair in split_by(query_text.build(), "&"):
        name = TextBuilder()
        value = TextBuilder()
        seen_equals = False
        for ch in pair:
            if ch == "=" and not seen_equals:
                seen_equals = True
            elif seen_equals:
                value.add(ch)
            else:
                name.add(ch)
        key = url_decode(name.build())
        if key != "":
            query.put(key, url_decode(value.build()))
    return segments, query
