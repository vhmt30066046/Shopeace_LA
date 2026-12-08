"""LA SHOPEACE web server (pure http.server).

    python server.py            -> http://127.0.0.1:8000
Environment: PORT, HOST, DB_PATH, DATABASE_URL (PostgreSQL), IMAGE_BASE_URL
"""
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from data.database import Database
from dsa.hash_map import HashMap
from dsa.json_tools import obj, parse_json, to_json
from dsa.number_tools import int_to_text, parse_int
from dsa.text_tools import starts_with
from interface.api_gateway.gateway import ApiGateway
from interface.api_gateway.http_tools import split_url
from logic.core_engine import ShoppingEngine

ROOT = os.path.dirname(os.path.abspath(__file__))
MAX_BODY = 65536
HTML = "text/html; charset=utf-8"
CSS = "text/css; charset=utf-8"
JS = "text/javascript; charset=utf-8"


def static_files():
    """Only these URLs can be read, so path tricks like /../ are impossible."""
    files = HashMap()
    for url, path, kind in (
            ("/", "customer/index.html", HTML),
            ("/admin", "admin/admin.html", HTML),
            ("/style.css", "shared/style.css", CSS),
            ("/common.js", "shared/common.js", JS),
            ("/app.js", "customer/app.js", JS),
            ("/admin.js", "admin/admin.js", JS)):
        files.put(url, (ROOT + "/interface/" + path, kind))
    return files


def seed_demo_catalog(database):
    """Add demo products that are missing; existing listings remain unchanged."""
    products = (
        ("LS-DEMO-001", "Wireless Noise-Cancelling Headphones", "Electronics", "SoundPro", 2290000, "Hanoi", "Vietnam", 4.8, 126, 82),
        ("LS-DEMO-002", "Minimal Everyday Backpack", "Fashion", "North Studio", 890000, "Hanoi", "Vietnam", 4.7, 94, 65),
        ("LS-DEMO-003", "Ceramic Coffee Mug Set", "Home & Living", "Atelier", 420000, "Da Nang", "Vietnam", 4.9, 212, 48),
        ("LS-DEMO-004", "Mechanical Gaming Keyboard", "Electronics", "Keyworks", 1490000, "Ho Chi Minh", "Vietnam", 4.6, 168, 37),
        ("LS-DEMO-005", "Classic Leather Watch", "Accessories", "Maison", 1890000, "Ho Chi Minh", "Vietnam", 4.7, 78, 29),
        ("LS-DEMO-006", "Portable Desk Lamp", "Home & Living", "Noma", 680000, "Hanoi", "Vietnam", 4.5, 55, 74),
        ("LS-DEMO-007", "Cotton Oversized T-Shirt", "Fashion", "Common Goods", 520000, "Ho Chi Minh", "Vietnam", 4.6, 143, 96),
        ("LS-DEMO-008", "Smart Fitness Band", "Electronics", "Pulse", 1190000, "Ho Chi Minh", "Vietnam", 4.4, 191, 44),
        ("LS-DEMO-009", "Reusable Water Bottle", "Lifestyle", "Evergreen", 360000, "Da Nang", "Vietnam", 4.8, 237, 88),
        ("LS-DEMO-010", "Canvas Sneakers", "Fashion", "Street Lab", 990000, "Hanoi", "Vietnam", 4.5, 109, 53),
        ("LS-DEMO-011", "Compact Bluetooth Speaker", "Electronics", "SoundPro", 790000, "Hanoi", "Vietnam", 4.7, 201, 69),
        ("LS-DEMO-012", "Handmade Woven Basket", "Home & Living", "Local Craft", 760000, "Hoi An", "Vietnam", 4.9, 64, 31),
        ("LS-DEMO-013", "Linen Bed Sheet Set", "Home & Living", "Soft Home", 1450000, "Hanoi", "Vietnam", 4.8, 88, 46),
        ("LS-DEMO-014", "Wireless Mouse", "Electronics", "TechEase", 390000, "Da Nang", "Vietnam", 4.6, 154, 79),
        ("LS-DEMO-015", "Scented Soy Candle", "Lifestyle", "Aura", 320000, "Ho Chi Minh", "Vietnam", 4.7, 117, 63),
        ("LS-DEMO-016", "Everyday Sunglasses", "Accessories", "Sunroom", 550000, "Ho Chi Minh", "Vietnam", 4.5, 72, 58),
        ("LS-DEMO-017", "Laptop Sleeve", "Electronics", "Carry Case", 280000, "Hanoi", "Vietnam", 4.7, 96, 84),
        ("LS-DEMO-018", "Classic Denim Jacket", "Fashion", "Blue Label", 1290000, "Ho Chi Minh", "Vietnam", 4.6, 132, 41),
        ("LS-DEMO-019", "Wooden Desk Organizer", "Home & Living", "Oak Studio", 620000, "Da Nang", "Vietnam", 4.8, 68, 55),
        ("LS-DEMO-020", "Insulated Lunch Box", "Lifestyle", "Daily Fresh", 480000, "Hanoi", "Vietnam", 4.7, 105, 67),
        ("LS-DEMO-021", "Slim Wallet", "Accessories", "Maison", 450000, "Ho Chi Minh", "Vietnam", 4.6, 83, 71),
        ("LS-DEMO-022", "USB-C Hub Adapter", "Electronics", "TechEase", 720000, "Ho Chi Minh", "Vietnam", 4.5, 146, 49),
        ("LS-DEMO-023", "Knit Beanie", "Fashion", "North Studio", 250000, "Da Lat", "Vietnam", 4.8, 91, 76),
        ("LS-DEMO-024", "Lego Toy Car", "Home & Living", "Chef's Table", 980000, "Hanoi", "Vietnam", 4.9, 124, 36),
        ("LS-DEMO-025", "Yoga Mat", "Lifestyle", "MoveWell", 650000, "Ho Chi Minh", "Vietnam", 4.7, 178, 60),
        ("LS-DEMO-026", "Gold Hoop Earrings", "Accessories", "Golden Hour", 340000, "Hanoi", "Vietnam", 4.6, 102, 52),
        ("LS-DEMO-027", "Action Camera", "Electronics", "Explore", 2190000, "Da Nang", "Vietnam", 4.5, 89, 33),
        ("LS-DEMO-028", "Organic Cotton Tote", "Fashion", "Common Goods", 210000, "Hanoi", "Vietnam", 4.8, 163, 92),
        ("LS-DEMO-029", "Aroma Diffuser", "Home & Living", "Aura", 590000, "Ho Chi Minh", "Vietnam", 4.7, 137, 57),
        ("LS-DEMO-030", "Travel Organizer Set", "Lifestyle", "Carry Case", 410000, "Da Nang", "Vietnam", 4.6, 114, 69),
    )
    images = (
        "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1575311373937-040b8e1fd5b6?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1549298916-b41d501d3772?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1523413651479-597eb2da0ad6?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1583845112203-2932990231d0?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1603006905003-be475563bc59?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1543076499-a6133cab0c7e?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1544816155-12df9643f363?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1531988042231-d39a9cc12a9a?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1627123424574-724758594e93?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1620799140408-edc6dcb6d633?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1523365280197-f1783db9febe?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1595590424283-b8f17842773f?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1594223274512-ad4803739b7c?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1529294471547-807c9e21c69d?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1502920917128-1aa500764cbd?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1605733524462-7e1c0f1c7d7e?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=700&q=80",
        "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=700&q=80",
    )
    index = 0
    for product in products:
        item_id, title, category, brand, price, location, shop_country, rating, reviews, stock = product
        if database.one("SELECT item_id FROM products WHERE item_id = ?", (item_id,)) is not None:
            index += 1
            continue
        shop_type = "local"
        if shop_country == "Overseas" or shop_country == "China":
            shop_type = "overseas"
        database.run(
            "INSERT INTO products (item_id, title, description, status, condition_text, "
            "cat_id, categories, brand, currency, price_min, price_max, discount, "
            "models_count, images, rating_avg, rating_count, comment_count, liked_count, "
            "shop_id, shop_name, shop_location, shop_detailed_location, shop_rating, "
            "shop_follower_count, shop_item_count, is_official_shop, is_shopee_verified, "
            "is_free_shipping, is_pre_order, estimated_days, shipping_fee_min, shop_type, "
            "category_name, stock, active) VALUES (?, ?, ?, 'normal', 'New', '', ?, ?, "
            "'VND', ?, ?, 0, 1, ?, ?, ?, 20, ?, 'LS-SHOP', ?, ?, '', 4.8, 500, 200, "
            "1, 1, 1, 0, 0, 60, ?, ?, ?, 1)",
            (item_id, title,
             "Thoughtfully selected for everyday use. Reliable quality, carefully packed, and ready to ship.",
             category, brand, price, price,
             images[index], rating, reviews, reviews // 3,
             brand + " Official", location, shop_type, category, stock))
        index += 1


def make_handler(gateway):
    files = static_files()
    lock = threading.Lock()  # one API request at a time keeps shared data safe

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def do_GET(self):
            self.serve("GET")

        def do_POST(self):
            self.serve("POST")

        def do_PUT(self):
            self.serve("PUT")

        def do_DELETE(self):
            self.serve("DELETE")

        def serve(self, method):
            if not starts_with(self.path, "/api/"):
                found = files.get(self.path) if method == "GET" else None
                if found is None:
                    self.reply(404, b"Not found", "text/plain")
                    return
                with open(found[0], "rb") as handle:
                    self.reply(200, handle.read(), found[1])
                return
            try:
                status, result = self.call_api(method)
            except Exception as error:  # never leak internals to the browser
                sys.stderr.write("Server error: %r\n" % error)
                status, result = 500, obj("error", "Something went wrong.")
            self.reply(status, to_json(result).encode("utf-8"), "application/json")

        def call_api(self, method):
            body = HashMap()
            length = parse_int(self.headers.get("Content-Length"), 0)
            if length < 0 or length > MAX_BODY:
                return 413, obj("error", "Request is too large.")
            if length > 0:
                raw = self.rfile.read(length)
                try:
                    body = parse_json(raw.decode("utf-8"))
                except ValueError:
                    return 400, obj("error", "Body must be valid JSON.")
                if not isinstance(body, HashMap):
                    return 400, obj("error", "Body must be a JSON object.")
            header = self.headers.get("Authorization", "")
            token = header[7:] if starts_with(header, "Bearer ") else ""
            segments, query = split_url(self.path)
            with lock:
                return gateway.handle(
                    method, segments, query, body, token, self.client_address[0])

        def reply(self, status, data, kind):
            size = 0
            for _ in data:
                size += 1
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", int_to_text(size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return Handler


def main():
    database = Database(os.environ.get("DB_PATH", ROOT + "/shopeace.db"))
    database.create_schema()
    seed_demo_catalog(database)
    database.run(
        "UPDATE products SET title = ? WHERE item_id = ?",
        ("Lego Toy Car", "LS-DEMO-024"))
    demo_images = (
        ("LS-DEMO-001", "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-002", "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-003", "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-004", "https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-005", "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-006", "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-007", "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-008", "https://images.unsplash.com/photo-1575311373937-040b8e1fd5b6?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-009", "https://images.unsplash.com/photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-010", "https://images.unsplash.com/photo-1549298916-b41d501d3772?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-011", "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-012", "https://images.unsplash.com/photo-1523413651479-597eb2da0ad6?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-013", "https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-014", "https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-015", "https://images.unsplash.com/photo-1603006905003-be475563bc59?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-016", "https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-017", "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-018", "https://images.unsplash.com/photo-1551028719-00167b16eac5?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-019", "https://images.unsplash.com/photo-1594620302200-9a762244a156?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-020", "https://images.unsplash.com/photo-1547592180-85f173990554?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-021", "https://images.unsplash.com/photo-1627123424574-724758594e93?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-022", "https://images.unsplash.com/photo-1620799140408-edc6dcb6d633?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-023", "https://images.unsplash.com/photo-1576871337622-98d48d1cf531?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-024", "https://images.unsplash.com/photo-1594736797933-d0501ba2fe65?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-025", "https://images.unsplash.com/photo-1544367567-0f2fcb009e0b?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-026", "https://images.unsplash.com/photo-1535632066927-ab7c9ab60908?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-027", "https://images.unsplash.com/photo-1502920917128-1aa500764cbd?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-028", "https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-029", "https://images.unsplash.com/photo-1541643600914-78b084683601?auto=format&fit=crop&w=700&q=80"),
        ("LS-DEMO-030", "https://images.unsplash.com/photo-1554342872-034a06541bad?auto=format&fit=crop&w=700&q=80"),
    )
    for item_id, image in demo_images:
        database.run("UPDATE products SET images = ? WHERE item_id = ?", (image, item_id))
    demo_prices = (
        ("LS-DEMO-001", 2290000), ("LS-DEMO-002", 890000),
        ("LS-DEMO-003", 420000), ("LS-DEMO-004", 1490000),
        ("LS-DEMO-005", 1890000), ("LS-DEMO-006", 680000),
        ("LS-DEMO-007", 520000), ("LS-DEMO-008", 1190000),
        ("LS-DEMO-009", 360000), ("LS-DEMO-010", 990000),
        ("LS-DEMO-011", 790000), ("LS-DEMO-012", 760000),
    )
    for item_id, price in demo_prices:
        database.run(
            "UPDATE products SET price_min = ?, price_max = ? WHERE item_id = ? "
            "AND currency = 'TWD'",
            (price, price, item_id))
    database.run("UPDATE products SET currency = 'VND' WHERE currency = 'TWD'")
    sys.stdout.write("Loading catalog from " + database.describe() + " ...\n")
    sys.stdout.flush()
    engine = ShoppingEngine(database)
    if engine.catalog.products.size == 0:
        sys.stdout.write("WARNING: no products. Run init_db.py first (see README).\n")
    host = os.environ.get("HOST", "127.0.0.1")
    port = parse_int(os.environ.get("PORT"), 8000)
    server = ThreadingHTTPServer((host, port), make_handler(ApiGateway(engine)))
    sys.stdout.write(
        int_to_text(engine.catalog.products.size) + " products ready.\n"
        + "Shop:  http://" + host + ":" + int_to_text(port) + "/\n"
        + "Admin: http://" + host + ":" + int_to_text(port) + "/admin\n")
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        sys.stdout.write("\nBye.\n")


if __name__ == "__main__":
    main()
