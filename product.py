"""Product record kept in memory (the long description stays in the database)."""
import os

from dsa.json_tools import obj
from dsa.text_tools import starts_with, text_length, to_lower

# Order matters: it matches the SELECT used to load the catalog.
CATALOG_COLUMNS = (
    "item_id, title, cat_id, category_name, brand, currency, price_min, price_max, "
    "discount, images, rating_avg, rating_count, comment_count, liked_count, shop_id, "
    "shop_name, shop_location, shop_type, is_official_shop, is_free_shipping, "
    "shipping_fee_min, stock, active")

# Shopee's image CDN for the Taiwan site. Change it if pictures do not load.
IMAGE_BASE = os.environ.get("IMAGE_BASE_URL", "https://down-tw.img.susercontent.com/file/")


class Product:
    def __init__(self, row):
        (self.item_id, self.title, self.cat_id, self.category_name, self.brand,
         self.currency, self.price_min, self.price_max, self.discount, self.image,
         self.rating_avg, self.rating_count, self.comment_count, self.liked_count,
         self.shop_id, self.shop_name, self.shop_location, self.shop_type,
         self.is_official_shop, self.is_free_shipping, self.shipping_fee,
         self.stock, self.active) = row
        self.set_search_text()

    def set_search_text(self):
        self.search_text = to_lower(self.title + " " + self.brand + " " + self.shop_name)
        self.search_size = text_length(self.search_text)

    def image_url(self):
        first = ""
        for ch in self.image:  # images are stored as "id1|id2|id3"
            if ch == "|":
                break
            first += ch
        if first == "" or starts_with(first, "http"):
            return first
        return IMAGE_BASE + first

    def card(self):
        return obj(
            "item_id", self.item_id, "title", self.title, "brand", self.brand,
            "category", self.category_name, "currency", self.currency,
            "price_min", self.price_min, "price_max", self.price_max,
            "discount", self.discount, "image", self.image_url(),
            "rating_avg", self.rating_avg, "rating_count", self.rating_count,
            "liked_count", self.liked_count, "shop_name", self.shop_name,
            "shop_location", self.shop_location, "shop_type", self.shop_type,
            "free_shipping", self.is_free_shipping == 1,
            "shipping_fee", self.shipping_fee, "stock", self.stock,
            "active", self.active == 1)
