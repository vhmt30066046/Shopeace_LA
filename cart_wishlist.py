"""Cart and Wishlist Manager (HashMap + Stack).

A cart is a HashMap item_id -> CartLine, cached as a "cart snapshot". Every
change pushes an Action (how things were BEFORE) on the user's Stack; Undo pops
the newest action and restores that state.
"""
from dsa.array import Array
from dsa.hash_map import HashMap
from dsa.json_tools import obj
from dsa.merge_sort import merge_sort
from dsa.number_tools import int_to_text, round2
from dsa.stack import Stack
from errors import AppError


class CartLine:
    def __init__(self, item_id, quantity, position):
        self.item_id = item_id
        self.quantity = quantity
        self.position = position


class Action:
    def __init__(self, kind, item_id, old_quantity, old_position, label):
        self.kind = kind  # "cart" or "wishlist"
        self.item_id = item_id
        self.old_quantity = old_quantity  # 0 = it was not there
        self.old_position = old_position
        self.label = label


class CartManager:
    def __init__(self, database, cache, catalog):
        self.database = database
        self.cache = cache
        self.catalog = catalog
        self.history = HashMap()  # user_id -> Stack of Actions

    # ---- loading (cache-aside) ----
    def cart_of(self, user_id):
        def load():
            lines = HashMap()
            rows = self.database.query(
                "SELECT item_id, quantity, position FROM cart_items WHERE user_id = ?",
                (user_id,))
            for row in rows:
                lines.put(row[0], CartLine(row[0], row[1], row[2]))
            return lines
        return self.cache.get_or_load("cart:" + int_to_text(user_id), load)

    def wishlist_of(self, user_id):
        def load():
            lines = HashMap()
            rows = self.database.query(
                "SELECT item_id, position FROM wishlist_items WHERE user_id = ?", (user_id,))
            for row in rows:
                lines.put(row[0], CartLine(row[0], 1, row[1]))
            return lines
        return self.cache.get_or_load("wish:" + int_to_text(user_id), load)

    # ---- writing ----
    def _store_cart(self, user_id, item_id, quantity, position):
        cart = self.cart_of(user_id)
        self.database.run(
            "DELETE FROM cart_items WHERE user_id = ? AND item_id = ?", (user_id, item_id))
        cart.remove(item_id)
        if quantity > 0:
            self.database.run(
                "INSERT INTO cart_items (user_id, item_id, quantity, position) "
                "VALUES (?, ?, ?, ?)", (user_id, item_id, quantity, position))
            cart.put(item_id, CartLine(item_id, quantity, position))

    def _store_wish(self, user_id, item_id, present, position):
        wishes = self.wishlist_of(user_id)
        self.database.run(
            "DELETE FROM wishlist_items WHERE user_id = ? AND item_id = ?", (user_id, item_id))
        wishes.remove(item_id)
        if present:
            self.database.run(
                "INSERT INTO wishlist_items (user_id, item_id, position) VALUES (?, ?, ?)",
                (user_id, item_id, position))
            wishes.put(item_id, CartLine(item_id, 1, position))

    def _remember(self, user_id, action):
        stack = self.history.get(user_id)
        if stack is None:
            stack = Stack()
            self.history.put(user_id, stack)
        stack.push(action)

    def _product(self, item_id):
        product = self.catalog.lookup(item_id)
        if product is None:
            raise AppError(404, "Product not found.")
        return product

    def set_quantity(self, user_id, item_id, quantity, label):
        """Set the cart quantity (0 removes the line) and record it for Undo."""
        product = self._product(item_id)
        line = self.cart_of(user_id).get(item_id)
        old_quantity = 0 if line is None else line.quantity
        if quantity < 0:
            raise AppError(400, "Quantity cannot be negative.")
        if quantity > 0 and product.active != 1:
            raise AppError(409, "This product is no longer on sale.")
        if quantity > old_quantity and quantity > product.stock:
            raise AppError(409, "Not enough stock for that quantity.")
        if quantity == old_quantity:
            return
        position = self.database.next_id("positions") if line is None else line.position
        self._store_cart(user_id, item_id, quantity, position)
        self._remember(user_id, Action("cart", item_id, old_quantity, position, label))

    def add(self, user_id, item_id, quantity):
        if quantity < 1:
            raise AppError(400, "Quantity must be at least 1.")
        line = self.cart_of(user_id).get(item_id)
        current = 0 if line is None else line.quantity
        self.set_quantity(user_id, item_id, current + quantity, "add to cart")

    def set_wish(self, user_id, item_id, present):
        self._product(item_id)
        line = self.wishlist_of(user_id).get(item_id)
        if present == (line is not None):
            return
        position = self.database.next_id("positions") if line is None else line.position
        self._store_wish(user_id, item_id, present, position)
        label = "add to wishlist" if present else "remove from wishlist"
        self._remember(user_id, Action(
            "wishlist", item_id, 0 if line is None else 1, position, label))

    def undo(self, user_id):
        stack = self.history.get(user_id)
        action = None if stack is None else stack.pop()
        if action is None:
            raise AppError(409, "There is nothing to undo.")
        if action.kind == "cart":
            self._store_cart(user_id, action.item_id, action.old_quantity, action.old_position)
        else:
            self._store_wish(user_id, action.item_id, action.old_quantity == 1,
                             action.old_position)
        return action.label

    def clear_after_checkout(self, user_id):
        self.cache.invalidate("cart:" + int_to_text(user_id))
        self.history.remove(user_id)

    # ---- reading ----
    def ordered_lines(self, lines):
        collected = Array()
        for node in lines.entries():
            collected.push(node.value)
        return merge_sort(collected, lambda a, b: a.position < b.position)

    def totals(self, user_id):
        """(item_count, subtotal, shipping). Shipping = highest fee per shop."""
        count = 0
        subtotal = 0.0
        shop_fees = HashMap()
        for node in self.cart_of(user_id).entries():
            line = node.value
            product = self.catalog.lookup(line.item_id)
            if product is None:
                continue
            count += line.quantity
            subtotal += product.price_min * line.quantity
            if product.shipping_fee > shop_fees.get(product.shop_id, 0.0):
                shop_fees.put(product.shop_id, product.shipping_fee)
        shipping = 0.0
        for node in shop_fees.entries():
            shipping += node.value
        return count, round2(subtotal), round2(shipping)

    def view(self, user_id):
        cart = Array()
        for line in self.ordered_lines(self.cart_of(user_id)):
            product = self.catalog.lookup(line.item_id)
            if product is not None:
                entry = product.card()
                entry.put("quantity", line.quantity)
                entry.put("line_total", round2(product.price_min * line.quantity))
                cart.push(entry)
        wishlist = Array()
        for line in self.ordered_lines(self.wishlist_of(user_id)):
            product = self.catalog.lookup(line.item_id)
            if product is not None:
                wishlist.push(product.card())
        count, subtotal, shipping = self.totals(user_id)
        stack = self.history.get(user_id)
        return obj("cart", cart, "wishlist", wishlist, "item_count", count,
                   "cart_lines", cart.size, "wishlist_count", wishlist.size,
                   "subtotal", subtotal, "shipping", shipping,
                   "total", round2(subtotal + shipping),
                   "can_undo", stack is not None and stack.size > 0)
