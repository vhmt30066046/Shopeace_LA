"""Hand-written number parsing and formatting (no int()/float()/str()/round())."""
from dsa.text_tools import TextBuilder, trim

_DIGITS = "0123456789"


def digit_value(ch):
    if "0" <= ch <= "9":
        return ord(ch) - 48
    return -1


def floor_int(value):
    """Largest int <= value for value >= 0, built from powers of two."""
    result = 0
    power = 1
    while power * 2 <= value:
        power = power * 2
    while power >= 1:
        if result + power <= value:
            result += power
        power = power // 2
    return result


def parse_number(text, default=None):
    """'12', '-3.5', '1.2e5' -> float. Anything else (nan, '', words) -> default."""
    if text is None:
        return default
    text = trim(text)
    sign = 1
    mantissa = 0
    decimals = 0
    exponent = 0
    exponent_sign = 1
    state = "start"
    digits_seen = False
    for ch in text:
        value = digit_value(ch)
        if value >= 0:
            if state == "exp" or state == "exp_digits":
                exponent = exponent * 10 + value
                state = "exp_digits"
                if exponent > 300:
                    return default
            else:
                mantissa = mantissa * 10 + value
                digits_seen = True
                if state == "fraction":
                    decimals += 1
                else:
                    state = "whole"
        elif (ch == "-" or ch == "+") and state == "start":
            sign = -1 if ch == "-" else 1
            state = "whole"
        elif (ch == "-" or ch == "+") and state == "exp":
            exponent_sign = -1 if ch == "-" else 1
        elif ch == "." and (state == "start" or state == "whole"):
            state = "fraction"
        elif (ch == "e" or ch == "E") and digits_seen and state != "exp":
            state = "exp"
        else:
            return default
    if not digits_seen or state == "exp":
        return default
    shift = exponent_sign * exponent - decimals
    if shift >= 0:
        number = mantissa * (10 ** shift) * 1.0
    else:
        number = mantissa / (10 ** -shift)
    return sign * number


def parse_int(text, default=None):
    number = parse_number(text, None)
    if number is None:
        return default
    if number < 0:
        return -floor_int(-number)
    return floor_int(number)


def to_whole(value, default=0):
    """Turn an int/float/None into an int (drops the fraction)."""
    if value is None:
        return default
    if value < 0:
        return -floor_int(-value)
    return floor_int(value)


def int_to_text(value):
    if value == 0:
        return "0"
    sign = ""
    if value < 0:
        sign = "-"
        value = -value
    text = ""
    while value > 0:
        text = _DIGITS[value % 10] + text
        value = value // 10
    return sign + text


def round2(value):
    """Round to 2 decimal places."""
    if value < 0:
        return -round2(-value)
    return floor_int(value * 100 + 0.5) / 100


def float_to_text(value):
    """Up to 6 decimals, trailing zeros removed."""
    if value != value or value > 1e18 or value < -1e18:
        return "null"
    sign = ""
    if value < 0:
        sign = "-"
        value = -value
    scaled = floor_int(value * 1000000 + 0.5)
    whole = scaled // 1000000
    fraction = scaled % 1000000
    if fraction == 0:
        return sign + int_to_text(whole)
    places = 6
    while fraction % 10 == 0:
        fraction = fraction // 10
        places -= 1
    builder = TextBuilder()
    builder.add(sign + int_to_text(whole) + ".")
    digits = int_to_text(fraction)
    written = 0
    for _ in digits:
        written += 1
    while written < places:
        builder.add("0")
        written += 1
    builder.add(digits)
    return builder.build()
