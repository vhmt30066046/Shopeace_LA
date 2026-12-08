"""Small JSON writer and recursive-descent parser.

JSON objects become our HashMap and JSON arrays become our Array, so the app
never needs Python's dict or list.
"""
from dsa.array import Array
from dsa.hash_map import HashMap
from dsa.number_tools import digit_value, float_to_text, int_to_text, parse_number
from dsa.text_tools import TextBuilder, text_length

_HEX = "0123456789abcdef"


def obj(*pairs):
    """obj("a", 1, "b", 2) -> HashMap {a: 1, b: 2}"""
    result = HashMap()
    key = None
    for item in pairs:
        if key is None:
            key = item
        else:
            result.put(key, item)
            key = None
    return result


def to_json(value):
    builder = TextBuilder()
    _write(value, builder)
    return builder.build()


def _write(value, out):
    if value is None:
        out.add("null")
    elif value is True:
        out.add("true")
    elif value is False:
        out.add("false")
    elif isinstance(value, int):
        out.add(int_to_text(value))
    elif isinstance(value, float):
        out.add(float_to_text(value))
    elif isinstance(value, str):
        _write_string(value, out)
    elif isinstance(value, Array):
        out.add("[")
        first = True
        for item in value:
            if not first:
                out.add(",")
            _write(item, out)
            first = False
        out.add("]")
    elif isinstance(value, HashMap):
        out.add("{")
        first = True
        for node in value.entries():
            if not first:
                out.add(",")
            _write_string(node.key, out)
            out.add(":")
            _write(node.value, out)
            first = False
        out.add("}")
    else:
        raise ValueError("cannot convert value to JSON")


def _write_string(text, out):
    out.add('"')
    for ch in text:
        code = ord(ch)
        if ch == '"' or ch == "\\":
            out.add("\\" + ch)
        elif ch == "\n":
            out.add("\\n")
        elif code < 32 or (code >= 0xD800 and code <= 0xDFFF):
            out.add("\\u" + _HEX[(code >> 12) & 15] + _HEX[(code >> 8) & 15]
                    + _HEX[(code >> 4) & 15] + _HEX[code & 15])
        else:
            out.add(ch)
    out.add('"')


class _Parser:
    def __init__(self, text):
        self.text = text
        self.size = text_length(text)
        self.position = 0

    def peek(self):
        while self.position < self.size:
            ch = self.text[self.position]
            if ch == " " or ch == "\n" or ch == "\r" or ch == "\t":
                self.position += 1
            else:
                return ch
        return ""

    def take(self):
        if self.position >= self.size:
            raise ValueError("unexpected end of JSON")
        ch = self.text[self.position]
        self.position += 1
        return ch

    def expect(self, wanted):
        if self.peek() != wanted:
            raise ValueError("invalid JSON")
        self.position += 1

    def value(self, depth):
        if depth > 20:
            raise ValueError("JSON is nested too deeply")
        ch = self.peek()
        if ch == "{":
            return self.object(depth)
        if ch == "[":
            return self.array(depth)
        if ch == '"':
            return self.string()
        return self.word()

    def object(self, depth):
        result = HashMap()
        self.expect("{")
        if self.peek() == "}":
            self.position += 1
            return result
        while True:
            if self.peek() != '"':
                raise ValueError("invalid JSON key")
            key = self.string()
            self.expect(":")
            result.put(key, self.value(depth + 1))
            if self.peek() == ",":
                self.position += 1
            else:
                self.expect("}")
                return result

    def array(self, depth):
        result = Array()
        self.expect("[")
        if self.peek() == "]":
            self.position += 1
            return result
        while True:
            result.push(self.value(depth + 1))
            if self.peek() == ",":
                self.position += 1
            else:
                self.expect("]")
                return result

    def hex4(self):
        code = 0
        count = 0
        while count < 4:
            ch = self.take()
            digit = digit_value(ch)
            if "a" <= ch <= "f":
                digit = ord(ch) - 87
            elif "A" <= ch <= "F":
                digit = ord(ch) - 55
            if digit < 0:
                raise ValueError("bad unicode escape")
            code = code * 16 + digit
            count += 1
        return code

    def string(self):
        self.expect('"')
        out = TextBuilder()
        while True:
            ch = self.take()
            if ch == '"':
                return out.build()
            if ch != "\\":
                out.add(ch)
                continue
            escape = self.take()
            if escape == "n":
                out.add("\n")
            elif escape == "t":
                out.add("\t")
            elif escape == "r":
                out.add("\r")
            elif escape == "b" or escape == "f":
                out.add(" ")
            elif escape == "u":
                code = self.hex4()
                if 0xD800 <= code <= 0xDBFF:  # first half of a surrogate pair
                    if self.take() != "\\" or self.take() != "u":
                        raise ValueError("bad surrogate pair")
                    low = self.hex4()
                    code = 0x10000 + (code - 0xD800) * 1024 + (low - 0xDC00)
                elif 0xDC00 <= code <= 0xDFFF:
                    raise ValueError("bad surrogate pair")
                out.add(chr(code))
            else:
                out.add(escape)

    def word(self):
        out = TextBuilder()
        while self.position < self.size:
            ch = self.text[self.position]
            if ch == "," or ch == "}" or ch == "]" or ch == " " or ch == "\n" or ch == "\r":
                break
            out.add(ch)
            self.position += 1
        word = out.build()
        if word == "true":
            return True
        if word == "false":
            return False
        if word == "null":
            return None
        number = parse_number(word)
        if number is None:
            raise ValueError("invalid JSON value")
        return number


def parse_json(text):
    parser = _Parser(text)
    result = parser.value(0)
    if parser.peek() != "":
        raise ValueError("extra text after JSON")
    return result
