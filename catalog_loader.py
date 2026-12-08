"""Read shopee_cleaned.csv (or the raw Kaggle CSV files) into the database.

Column names are compared without case or underscores, so both `item_id`
(cleaned file) and `itemId` (raw Kaggle file) work.
"""
import csv
import os
import sys

from dsa.array import Array
from dsa.hash_map import HashMap, hash_key
from dsa.merge_sort import merge_sort
from dsa.number_tools import parse_int, parse_number, round2
from dsa.text_tools import (TextBuilder, has_text, is_letter_or_digit, starts_with,
                            text_length, to_lower, trim)

RAW_PRICE_UNIT = 100000  # the raw Kaggle export stores price units as 100000

INSERT_COLUMNS = (
    "item_id, title, description, status, condition_text, cat_id, categories, brand, "
    "currency, price_min, price_max, discount, models_count, images, rating_avg, "
    "rating_count, comment_count, liked_count, shop_id, shop_name, shop_location, "
    "shop_detailed_location, shop_rating, shop_follower_count, shop_item_count, "
    "is_official_shop, is_shopee_verified, is_free_shipping, is_pre_order, "
    "estimated_days, shipping_fee_min, shop_type, category_name, stock, active")
COLUMN_COUNT = 35
BATCH_SIZE = 200

_OVERSEAS = ("overseas", "mainland", "china", "hong kong", "japan", "korea",
             "shenzhen", "guangdong", "海外", "中國", "中国", "大陸", "大陆", "香港",
             "日本", "韓國", "韩国", "深圳", "廣東", "广东", "浙江", "福建")
_LOCAL = ("taiwan", "taipei", "taoyuan", "taichung", "tainan", "kaohsiung",
          "hsinchu", "keelung", "changhua", "pingtung", "chiayi", "miaoli",
          "nantou", "yunlin", "yilan", "hualien", "taitung", "penghu", "kinmen",
          "台灣", "臺灣", "台北", "臺北", "新北", "桃園", "台中", "臺中", "台南", "臺南",
          "高雄", "基隆", "新竹", "苗栗", "彰化", "南投", "雲林", "嘉義", "屏東",
          "宜蘭", "花蓮", "台東", "臺東", "澎湖", "金門", "連江")


def clean_text(value):
    """Turn NaN / null / locked values into an empty string."""
    if value is None:
        return ""
    short = value[0:12]
    if short == value:  # only short values can be a "missing" marker
        marker = to_lower(trim(value))
        if (marker == "" or marker == "nan" or marker == "null" or marker == "none"
                or marker == "[premium]"):
            return ""
    return value


def drop_nul(text):
    """PostgreSQL text cannot hold the NUL character."""
    for ch in text:
        if ch == "\x00":
            kept = TextBuilder()
            for other in text:
                if other != "\x00":
                    kept.add(other)
            return kept.build()
    return text


def clean_id(value):
    """'123.0' -> '123' (pandas often writes ids as floats)."""
    value = trim(clean_text(value))
    size = text_length(value)
    if size > 2 and value[size - 2:size] == ".0":
        return value[0:size - 2]
    return value


def to_flag(value):
    word = to_lower(trim(clean_text(value)))
    if word == "true" or word == "1" or word == "1.0" or word == "yes":
        return 1
    return 0


def number_or(value, default):
    return parse_number(clean_text(value), default)


def whole_or(value, default):
    return parse_int(clean_text(value), default)


def quoted_strings(text):
    """All "..." or '...' pieces of a JSON or Python-list text."""
    found = Array()
    quote = ""
    piece = TextBuilder()
    for ch in text:
        if quote == "":
            if ch == '"' or ch == "'":
                quote = ch
                piece = TextBuilder()
        elif ch == quote:
            found.push(piece.build())
            quote = ""
        else:
            piece.add(ch)
    return found


def parse_categories(text):
    """Return category names, top level first. Accepts JSON, list or 'A > B'."""
    text = trim(clean_text(text))
    names = Array()
    if text == "":
        return names
    if text[0] == "[":
        strings = quoted_strings(text)
        take_next = False
        for piece in strings:
            if take_next:
                names.push(piece)
                take_next = False
            elif piece == "display_name":
                take_next = True
        if names.size == 0:
            for piece in strings:
                if piece != "catid":
                    names.push(piece)
        return names
    piece = TextBuilder()
    for ch in text:
        if ch == ">" or ch == "|":
            names.push(trim(piece.build()))
            piece = TextBuilder()
        else:
            piece.add(ch)
    names.push(trim(piece.build()))
    return names


def parse_images(text):
    """Any list-like text -> 'id1|id2|id3' (first 5 pictures)."""
    out = TextBuilder()
    token = TextBuilder()
    kept = 0
    for ch in clean_text(text) + ",":
        if is_letter_or_digit(ch) or ch == "-" or ch == "_" or ch == "." or ch == "/" or ch == ":":
            token.add(ch)
        else:
            word = token.build()
            token = TextBuilder()
            if word != "" and kept < 5:
                if kept > 0:
                    out.add("|")
                out.add(word)
                kept += 1
    return out.build()


def join_names(names):
    out = TextBuilder()
    first = True
    for name in names:
        if not first:
            out.add(" > ")
        out.add(name)
        first = False
    return out.build()


def classify_shop(location, detailed_location, is_official):
    """official > overseas > local > other (first rule that matches wins)."""
    if is_official == 1:
        return "official"
    text = to_lower(location + " " + detailed_location)
    for word in _OVERSEAS:
        if has_text(text, word):
            return "overseas"
    for word in _LOCAL:
        if has_text(text, word):
            return "local"
    return "other"


def normalise_header(name):
    out = TextBuilder()
    for ch in to_lower(name):
        if is_letter_or_digit(ch):
            out.add(ch)
    return out.build()


def find_csv_files(path):
    """A single file, or every .csv inside a folder (newest name first)."""
    files = Array()
    if os.path.isfile(path):
        files.push(path)
        return files
    for folder, _, names in os.walk(path):
        for name in names:
            lowered = to_lower(name)
            size = text_length(lowered)
            if size > 4 and lowered[size - 4:size] == ".csv":
                files.push(folder + "/" + name)
    return merge_sort(files, lambda a, b: a > b)


def read_rows(path):
    """Yield (columns, cells) for every data row of one CSV file."""
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        columns = HashMap(128)
        is_header = True
        for row in reader:
            if is_header:
                index = 0
                for name in row:
                    columns.put(normalise_header(name), index)
                    index += 1
                is_header = False
                continue
            cells = Array(64)
            for value in row:
                cells.push(value)
            yield columns, cells


def cell(columns, cells, name):
    index = columns.get(name)
    if index is None or index >= cells.size:
        return ""
    return cells.block[index]


def detect_price_divisor(files):
    """Raw exports have every price >= 100000; cleaned files do not."""
    smallest = None
    for path in files:
        for columns, cells in read_rows(path):
            price = number_or(cell(columns, cells, "pricemin"), None)
            if price is not None and price > 0:
                if smallest is None or price < smallest:
                    smallest = price
    if smallest is not None and smallest >= RAW_PRICE_UNIT:
        return RAW_PRICE_UNIT
    return 1


def build_record(columns, cells, divisor):
    def get(name):
        return cell(columns, cells, name)

    item_id = clean_id(get("itemid"))
    title = trim(drop_nul(clean_text(get("title"))))
    if item_id == "" or title == "":
        return None

    price_min = number_or(get("pricemin"), 0.0) / divisor
    price_max = number_or(get("pricemax"), 0.0) / divisor
    if price_min <= 0:
        price_min = price_max
    if price_max < price_min:
        price_max = price_min
    price_min = round2(price_min)
    price_max = round2(price_max)

    status = to_lower(trim(clean_text(get("status"))))
    blocked = (status == "banned" or status == "deleted" or status == "offensive_hide"
               or status == "0" or status == "0.0")
    active = 0 if blocked or price_min <= 0 else 1

    fee = number_or(get("shippingfeemin"), 0.0) / divisor
    if fee < 0:
        fee = 0.0
    official = to_flag(get("isofficialshop"))
    free = to_flag(get("isfreeshipping"))
    location = trim(clean_text(get("shoplocation")))
    detailed = trim(clean_text(get("shopdetailedlocation")))
    names = parse_categories(get("categories"))
    top_category = "Other"
    if names.size > 0 and names.get(0) != "":
        top_category = names.get(0)

    # The dataset has no stock column, so each product gets a demo value 5..100
    # that is always the same for the same item_id. Admin can change it.
    stock = 5 + hash_key(item_id) % 96

    return (
        item_id, title, drop_nul(clean_text(get("description"))), status,
        clean_text(get("condition")), clean_id(get("catid")), join_names(names),
        trim(clean_text(get("brand"))), trim(clean_text(get("currency"))) or "VND",
        price_min, price_max, number_or(get("discount"), 0.0),
        whole_or(get("modelscount"), 0), parse_images(get("images")),
        round2(number_or(get("ratingavg"), 0.0)), whole_or(get("ratingcount"), 0),
        whole_or(get("commentcount"), 0), whole_or(get("likedcount"), 0),
        clean_id(get("shopid")), trim(clean_text(get("shopname"))), location, detailed,
        round2(number_or(get("shoprating"), 0.0)),
        whole_or(get("shopfollowercount"), 0), whole_or(get("shopitemcount"), 0),
        official, to_flag(get("isshopeeverified")), free, to_flag(get("ispreorder")),
        whole_or(get("estimateddays"), 0), 0.0 if free == 1 else round2(fee),
        classify_shop(location, detailed, official), top_category, stock, active)


def insert_batch(database, batch):
    one_row = "(" + "?, " * (COLUMN_COUNT - 1) + "?)"
    sql = TextBuilder()
    sql.add("INSERT INTO products (" + INSERT_COLUMNS + ") VALUES ")
    params = ()
    first = True
    for record in batch:
        if not first:
            sql.add(", ")
        sql.add(one_row)
        params += record
        first = False
    database.run(sql.build(), params)


def load_csv(database, path, divisor=None, log=None):
    """Load products. Returns (loaded, skipped, divisor)."""
    csv.field_size_limit(sys.maxsize)
    files = find_csv_files(path)
    if files.size == 0:
        raise ValueError("No .csv file found at " + path)
    if divisor is None:
        divisor = detect_price_divisor(files)

    seen = HashMap(65536)
    batch = Array(BATCH_SIZE)
    loaded = 0
    skipped = 0
    database.begin()
    try:
        for file_path in files:
            for columns, cells in read_rows(file_path):
                if not columns.has("itemid") or not columns.has("pricemin"):
                    raise ValueError("CSV needs item_id and price_min columns: " + file_path)
                record = build_record(columns, cells, divisor)
                if record is None or seen.has(record[0]):
                    skipped += 1
                    continue
                seen.put(record[0], True)
                batch.push(record)
                loaded += 1
                if batch.size == BATCH_SIZE:
                    insert_batch(database, batch)
                    batch = Array(BATCH_SIZE)
                    if log is not None and loaded % 5000 == 0:
                        log(loaded)
        if batch.size > 0:
            insert_batch(database, batch)
        database.commit()
    except Exception:
        database.rollback()
        raise
    return loaded, skipped, divisor
