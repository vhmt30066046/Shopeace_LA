"""Filter and Sort Engine (Merge Sort + Binary Search).

Two indexes are merge-sorted once at start-up:
  price_index  - cheapest first
  rating_index - best rated first
A price range on the price index is found with two binary searches, so we only
walk the products inside the range. Other filters are checked one by one.
"""
from data.product import Product  # noqa: F401  (type of the items)
from dsa.array import Array
from dsa.binary_search import insert_position, lower_bound, upper_bound
from dsa.hash_map import HashMap
from dsa.merge_sort import merge_sort
from dsa.text_tools import contains, text_length, to_lower, trim


def price_before(a, b):
    if a.price_min != b.price_min:
        return a.price_min < b.price_min
    return a.item_id < b.item_id


def rating_before(a, b):
    if a.rating_avg != b.rating_avg:
        return a.rating_avg > b.rating_avg
    if a.rating_count != b.rating_count:
        return a.rating_count > b.rating_count
    return a.item_id < b.item_id


def _price_of(product):
    return product.price_min


class SearchQuery:
    def __init__(self):
        self.text = ""
        self.category = ""
        self.shop_type = ""
        self.shop_name = ""
        self.min_price = None
        self.max_price = None
        self.min_rating = None
        self.sort = "rating"  # rating | price_asc | price_desc
        self.page = 1
        self.page_size = 24
        self.include_inactive = False


class Catalog:
    def __init__(self, products):
        self.products = products
        self.by_id = HashMap(65536)
        for product in products:
            self.by_id.put(product.item_id, product)
        self.price_index = merge_sort(products, price_before)
        self.rating_index = merge_sort(products, rating_before)

    def lookup(self, item_id):
        return self.by_id.get(item_id)

    def add(self, product):
        self.products.push(product)
        self.by_id.put(product.item_id, product)
        self.price_index.insert_at(
            insert_position(self.price_index, product, price_before), product)
        self.rating_index.insert_at(
            insert_position(self.rating_index, product, rating_before), product)

    def change_price(self, product, price_min, price_max):
        """Take the product out of the price index and put it back in order."""
        old_spot = insert_position(self.price_index, product, price_before)
        self.price_index.remove_at(old_spot)
        product.price_min = price_min
        product.price_max = price_max
        self.price_index.insert_at(
            insert_position(self.price_index, product, price_before), product)

    def search(self, query):
        """Return (Array of products on the requested page, total matches)."""
        text = to_lower(trim(query.text))
        text_size = text_length(text)
        shop = to_lower(trim(query.shop_name))
        shop_size = text_length(shop)

        if query.sort == "price_asc" or query.sort == "price_desc":
            index = self.price_index
            start = 0
            end = index.size
            if query.min_price is not None:
                start = lower_bound(index, query.min_price, _price_of)
            if query.max_price is not None:
                end = upper_bound(index, query.max_price, _price_of)
        else:
            index = self.rating_index
            start = 0
            end = index.size

        position = start
        step = 1
        if query.sort == "price_desc":
            position = end - 1
            step = -1

        first_wanted = (query.page - 1) * query.page_size
        page = Array(query.page_size)
        total = 0
        remaining = end - start
        while remaining > 0:
            product = index.block[position]
            position += step
            remaining -= 1
            if product.active != 1 and not query.include_inactive:
                continue
            if query.min_price is not None and product.price_min < query.min_price:
                continue
            if query.max_price is not None and product.price_min > query.max_price:
                continue
            if query.min_rating is not None and product.rating_avg < query.min_rating:
                continue
            if query.shop_type != "" and product.shop_type != query.shop_type:
                continue
            if query.category != "" and product.category_name != query.category:
                continue
            if shop_size > 0:
                name = to_lower(product.shop_name)
                if not contains(name, text_length(name), shop, shop_size):
                    continue
            if text_size > 0 and not contains(
                    product.search_text, product.search_size, text, text_size):
                continue
            if total >= first_wanted and page.size < query.page_size:
                page.push(product)
            total += 1
        return page, total

    def categories(self):
        seen = HashMap()
        names = Array()
        for product in self.products:
            if product.active == 1 and not seen.has(product.category_name):
                seen.put(product.category_name, True)
                names.push(product.category_name)
        return merge_sort(names, lambda a, b: a < b)
