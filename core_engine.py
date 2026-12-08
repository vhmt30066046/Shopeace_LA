"""Core Shopping Engine: receives requests, applies business rules, calls the
modules and reads/writes the data layer (through the cache where useful)."""
import secrets

from data.cache_service import CacheService
from data.product import CATALOG_COLUMNS, Product
from dsa.array import Array
from dsa.hash_map import HashMap
from dsa.json_tools import obj
from dsa.number_tools import float_to_text, int_to_text, round2
from dsa.text_tools import text_length, trim
from errors import AppError
from logic.auth_service import AuthService
from logic.cart_wishlist import CartManager
from logic.filter_sort_engine import Catalog
from logic.order_processing import OrderProcessor
from logic.recommendation import Recommender


def cards(products):
    result = Array(products.size)
    for product in products:
        result.push(product.card())
    return result


class ShoppingEngine:
    def __init__(self, database):
        self.database = database
        self.cache = CacheService()
        products = Array(1024)
        for row in database.query("SELECT " + CATALOG_COLUMNS + " FROM products"):
            products.push(Product(row))
        self.catalog = Catalog(products)
        self.auth = AuthService(database, self.cache)
        self.carts = CartManager(database, self.cache, self.catalog)
        self.orders = OrderProcessor(database, self.catalog, self.carts)
        self.recommender = Recommender(self.catalog, self.orders.sold)
        self.version = 0  # part of cache keys: bump it to forget old results
        self.viewed = HashMap()  # user_id -> Array of recently viewed item ids

    def changed(self):
        self.version += 1

    # ---- browsing ----
    def search(self, query):
        key = "search:" + int_to_text(self.version)
        for part in (query.text, query.category, query.shop_type, query.shop_name,
                     query.sort):
            key += "\x1f" + part
        for number in (query.min_price, query.max_price, query.min_rating,
                       query.page, query.page_size):
            key += "\x1f" + ("" if number is None else float_to_text(number))
        key += "\x1f1" if query.include_inactive else "\x1f0"

        def load():
            page, total = self.catalog.search(query)
            pages = (total + query.page_size - 1) // query.page_size
            return obj("products", cards(page), "total", total,
                       "page", query.page, "pages", pages)

        return self.cache.get_or_load(key, load)

    def product_detail(self, item_id, user_id):
        product = self.catalog.lookup(item_id)
        if product is None or product.active != 1:
            raise AppError(404, "Product not found.")

        def load():  # hot product: description comes from the database once
            row = self.database.one(
                "SELECT description, categories, shop_rating, shop_follower_count, "
                "is_pre_order, estimated_days, condition_text, is_shopee_verified "
                "FROM products WHERE item_id = ?", (item_id,))
            return obj("description", row[0], "categories", row[1], "shop_rating", row[2],
                       "shop_followers", row[3], "pre_order", row[4] == 1,
                       "estimated_days", row[5], "condition", row[6],
                       "verified_shop", row[7] == 1)

        self._remember_view(user_id, item_id)
        result = product.card()
        for node in self.cache.get_or_load("product:" + item_id, load).entries():
            result.put(node.key, node.value)
        result.put("similar", cards(self.recommender.recommend(self._one(item_id), 6)))
        return result

    def _one(self, item_id):
        seeds = Array(1)
        seeds.push(item_id)
        return seeds

    def _remember_view(self, user_id, item_id):
        recent = self.viewed.get(user_id)
        if recent is None:
            recent = Array()
            self.viewed.put(user_id, recent)
        for seen in recent:
            if seen == item_id:
                return
        recent.push(item_id)
        if recent.size > 10:
            recent.remove_at(0)

    def home(self, user_id):
        best = self.cache.get_or_load(
            "best:" + int_to_text(self.version),
            lambda: cards(self.recommender.best_sellers(12)))
        seeds = Array()
        for node in self.carts.cart_of(user_id).entries():
            seeds.push(node.key)
        for node in self.carts.wishlist_of(user_id).entries():
            seeds.push(node.key)
        for item_id in self.viewed.get(user_id, Array(1)):
            seeds.push(item_id)
        for item_id in self._bought(user_id):
            seeds.push(item_id)
        return obj("best_sellers", best,
                   "recommended", cards(self.recommender.recommend(seeds, 12)))

    def _bought(self, user_id):
        result = Array()
        for row in self.database.query(
                "SELECT i.item_id FROM order_items i JOIN orders o ON o.id = i.order_id "
                "WHERE o.user_id = ? AND o.status <> ?", (user_id, "PAYMENT_FAILED")):
            result.push(row[0])
        return result

    # ---- checkout ----
    def checkout(self, session, address, method, simulate_failure):
        order = self.orders.checkout(session, address, method, simulate_failure)
        self.changed()
        return order

    def cancel_order(self, order_id, user_id=None):
        order = self.orders.cancel(order_id, user_id)
        self.changed()
        return order

    # ---- administration ----
    def _check_prices(self, price_min, price_max, stock):
        if price_min <= 0 or price_min > 100000000:
            raise AppError(400, "Price must be more than 0.")
        if price_max < price_min or price_max > 100000000:
            raise AppError(400, "Maximum price cannot be below the minimum price.")
        if stock < 0 or stock > 1000000:
            raise AppError(400, "Stock must be between 0 and 1,000,000.")

    def _check_title(self, title):
        if text_length(title) < 3 or text_length(title) > 300:
            raise AppError(400, "Title must be 3 to 300 characters.")

    def update_product(self, item_id, title, price_min, price_max, stock, active):
        """Any argument that is None stays as it is."""
        product = self.catalog.lookup(item_id)
        if product is None:
            raise AppError(404, "Product not found.")
        title = product.title if title is None else trim(title)
        price_min = product.price_min if price_min is None else round2(price_min)
        if price_max is None:
            price_max = price_min if price_min > product.price_max else product.price_max
        price_max = round2(price_max)
        stock = product.stock if stock is None else stock
        active = product.active if active is None else (1 if active else 0)
        self._check_title(title)
        self._check_prices(price_min, price_max, stock)
        self.database.run(
            "UPDATE products SET title = ?, price_min = ?, price_max = ?, stock = ?, "
            "active = ? WHERE item_id = ?",
            (title, price_min, price_max, stock, active, item_id))
        self.catalog.change_price(product, price_min, price_max)
        product.title = title
        product.stock = stock
        product.active = active
        product.set_search_text()
        self.cache.invalidate("product:" + item_id)
        self.changed()
        return product.card()

    def create_product(self, title, price, stock, category, brand):
        title = trim(title)
        price = round2(price)
        category = trim(category) or "Other"
        self._check_title(title)
        self._check_prices(price, price, stock)
        item_id = "LS" + secrets.token_hex(6)
        self.database.run(
            "INSERT INTO products (item_id, title, description, status, condition_text, "
            "cat_id, categories, brand, currency, price_min, price_max, discount, "
            "models_count, images, rating_avg, rating_count, comment_count, liked_count, "
            "shop_id, shop_name, shop_location, shop_detailed_location, shop_rating, "
            "shop_follower_count, shop_item_count, is_official_shop, is_shopee_verified, "
            "is_free_shipping, is_pre_order, estimated_days, shipping_fee_min, shop_type, "
            "category_name, stock, active) VALUES (?, ?, '', 'normal', 'New', '', ?, ?, "
            "'VND', ?, ?, 0, 1, '', 0, 0, 0, 0, 'LASHOPEACE', 'LA SHOPEACE', 'Vietnam', '', "
            "0, 0, 0, 1, 1, 1, 0, 0, 0, 'official', ?, ?, 1)",
            (item_id, title, category, trim(brand), price, price, category, stock))
        row = self.database.one(
            "SELECT " + CATALOG_COLUMNS + " FROM products WHERE item_id = ?", (item_id,))
        product = Product(row)
        self.catalog.add(product)
        self.recommender.link(product)
        self.changed()
        return product.card()

    def summary(self):
        active = 0
        low_stock = 0
        for product in self.catalog.products:
            if product.active == 1:
                active += 1
                if product.stock <= 5:
                    low_stock += 1
        orders = 0
        revenue = 0.0
        for row in self.database.query("SELECT total, payment_status FROM orders"):
            orders += 1
            if row[1] == "PAID":
                revenue += row[0]
        return obj("products", self.catalog.products.size, "active", active,
                   "low_stock", low_stock, "orders", orders, "revenue", round2(revenue),
                   "queue_size", self.orders.queue.size,
                   "next_order", self.orders.queue.peek(),
                   "cache_hits", self.cache.hits, "cache_misses", self.cache.misses)
