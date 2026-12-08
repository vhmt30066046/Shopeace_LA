"""API Gateway: rate limit -> route -> token check -> handler -> response."""
from dsa.json_tools import obj
from dsa.number_tools import parse_number, to_whole
from errors import AppError
from interface.api_gateway.rate_limiter import RateLimiter
from interface.api_gateway.router import Router
from logic.filter_sort_engine import SearchQuery


class Request:
    def __init__(self, query, body, session, params):
        self.query = query
        self.body = body
        self.session = session
        self.params = params

    def text(self, name, default=""):
        value = self.body.get(name)
        return value if isinstance(value, str) else default

    def number(self, name, required=False):
        value = self.body.get(name)
        if isinstance(value, float):
            return value
        if required or value is not None:
            raise AppError(400, "'" + name + "' must be a number.")
        return None

    def whole(self, name, default=None):
        value = self.number(name)
        if value is None:
            return default
        if value < -1000000000 or value > 1000000000:
            raise AppError(400, "'" + name + "' is out of range.")
        return to_whole(value)

    def order_id(self):
        value = parse_number(self.params.get(0))
        if value is None or value < 1 or value > 1000000000:
            raise AppError(404, "Order not found.")
        return to_whole(value)


def read_search(query):
    search = SearchQuery()
    search.text = query.get("q", "")[0:100]
    search.category = query.get("category", "")
    search.shop_type = query.get("shop_type", "")
    search.shop_name = query.get("shop", "")[0:100]
    search.min_price = parse_number(query.get("min_price"))
    search.max_price = parse_number(query.get("max_price"))
    search.min_rating = parse_number(query.get("min_rating"))
    search.sort = query.get("sort", "rating")
    page = to_whole(parse_number(query.get("page"), 1))
    if page < 1 or page > 100000:
        page = 1
    search.page = page
    return search


class ApiGateway:
    def __init__(self, engine):
        self.engine = engine
        self.general_limit = RateLimiter(150, 10)  # 150 requests / 10 s
        self.login_limit = RateLimiter(20, 60)     # 20 login tries / minute
        self.router = Router()
        self._register_routes()

    def handle(self, method, segments, query, body, token, client):
        """Return (status code, HashMap response)."""
        if not self.general_limit.allow(client):
            return 429, obj("error", "Too many requests. Slow down a little.")
        route, params = self.router.lookup(method, segments)
        if route is None:
            return 404, obj("error", "Not found.")
        is_login = (method == "POST" and segments.size > 1
                    and (segments.get(segments.size - 1) == "login"
                         or segments.get(segments.size - 1) == "register"))
        if is_login and not self.login_limit.allow(client):
            return 429, obj("error", "Too many attempts. Wait a minute.")
        try:
            session = self.engine.auth.check_token(token)
            if route.role is not None:
                if session is None:
                    raise AppError(401, "Please log in.")
                if route.role != "any" and session.role != route.role:
                    raise AppError(403, "You do not have access to this.")
            return 200, route.handler(Request(query, body, session, params))
        except AppError as error:
            return error.status, obj("error", error.message)

    def _register_routes(self):
        engine = self.engine
        add = self.router.add

        # ---- accounts ----
        def register(r):
            engine.auth.register(r.text("username"), r.text("password"))
            return obj("message", "Account created. You can log in now.")

        def session_reply(session):
            return obj("token", session.token, "username", session.username,
                       "role", session.role)

        def logout(r):
            engine.auth.logout(r.session.token)
            return obj("message", "Logged out.")

        add("POST", "/api/register", None, register)
        add("POST", "/api/login", None, lambda r: session_reply(
            engine.auth.login(r.text("username"), r.text("password"))))
        add("POST", "/api/admin/login", None, lambda r: session_reply(
            engine.auth.admin_login(r.text("username"), r.text("password"))))
        add("POST", "/api/logout", "any", logout)
        add("GET", "/api/me", "any", lambda r: session_reply(r.session))

        # ---- browsing ----
        add("GET", "/api/products", "customer",
            lambda r: engine.search(read_search(r.query)))
        add("GET", "/api/products/:id", "customer",
            lambda r: engine.product_detail(r.params.get(0), r.session.user_id))
        add("GET", "/api/categories", "customer",
            lambda r: obj("categories", engine.catalog.categories()))
        add("GET", "/api/home", "customer", lambda r: engine.home(r.session.user_id))

        # ---- cart and wishlist ----
        def cart_view(r):
            return engine.carts.view(r.session.user_id)

        def cart_add(r):
            engine.carts.add(r.session.user_id, r.text("item_id"), r.whole("quantity", 1))
            return cart_view(r)

        def cart_set(r):
            quantity = r.whole("quantity")
            if quantity is None:
                raise AppError(400, "Quantity is required.")
            engine.carts.set_quantity(
                r.session.user_id, r.params.get(0), quantity, "change quantity")
            return cart_view(r)

        def cart_remove(r):
            engine.carts.set_quantity(
                r.session.user_id, r.params.get(0), 0, "remove from cart")
            return cart_view(r)

        def wish(present):
            def handler(r):
                engine.carts.set_wish(r.session.user_id, r.params.get(0), present)
                return cart_view(r)
            return handler

        def undo(r):
            label = engine.carts.undo(r.session.user_id)
            view = cart_view(r)
            view.put("undone", label)
            return view

        add("GET", "/api/cart", "customer", cart_view)
        add("POST", "/api/cart", "customer", cart_add)
        add("PUT", "/api/cart/:id", "customer", cart_set)
        add("DELETE", "/api/cart/:id", "customer", cart_remove)
        add("POST", "/api/wishlist/:id", "customer", wish(True))
        add("DELETE", "/api/wishlist/:id", "customer", wish(False))
        add("POST", "/api/undo", "customer", undo)

        # ---- orders ----
        add("POST", "/api/checkout", "customer", lambda r: engine.checkout(
            r.session, r.text("address"), r.text("payment_method"),
            r.body.get("simulate_failure") is True))
        add("GET", "/api/orders", "customer",
            lambda r: obj("orders", engine.orders.list_orders(r.session.user_id)))
        add("POST", "/api/orders/:id/cancel", "customer",
            lambda r: engine.cancel_order(r.order_id(), r.session.user_id))

        # ---- administrator ----
        def admin_products(r):
            search = read_search(r.query)
            search.include_inactive = True
            return engine.search(search)

        def admin_update(r):
            active = r.body.get("active")
            title = r.body.get("title")
            return engine.update_product(
                r.params.get(0), title if isinstance(title, str) else None,
                r.number("price_min"), r.number("price_max"), r.whole("stock"),
                active if isinstance(active, bool) else None)

        add("GET", "/api/admin/summary", "admin", lambda r: engine.summary())
        add("GET", "/api/admin/products", "admin", admin_products)
        add("POST", "/api/admin/products", "admin", lambda r: engine.create_product(
            r.text("title"), r.number("price", True), r.whole("stock", 0),
            r.text("category"), r.text("brand")))
        add("PUT", "/api/admin/products/:id", "admin", admin_update)
        add("GET", "/api/admin/orders", "admin",
            lambda r: obj("orders", engine.orders.list_orders()))
        add("POST", "/api/admin/orders/process-next", "admin",
            lambda r: engine.orders.process_next())
        add("POST", "/api/admin/orders/:id/advance", "admin",
            lambda r: engine.orders.advance(r.order_id()))
        add("POST", "/api/admin/orders/:id/cancel", "admin",
            lambda r: engine.cancel_order(r.order_id()))
        add("POST", "/api/admin/orders/:id/verify", "admin",
            lambda r: engine.orders.verify(r.order_id()))
