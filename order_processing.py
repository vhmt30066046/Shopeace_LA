"""Order Processing Module (Queue).

Checkout: check stock -> simulate payment -> save order -> reduce stock ->
put the order id in the fulfilment Queue. The admin processes the queue first
in, first out: PENDING -> PROCESSING -> SHIPPED -> DELIVERED.
"""
import secrets

from dsa.array import Array
from dsa.hash_map import HashMap
from dsa.json_tools import obj
from dsa.merge_sort import merge_sort
from dsa.number_tools import int_to_text, round2
from dsa.queue import Queue
from dsa.text_tools import TextBuilder, text_length, trim
from errors import AppError
from logic.auth_service import now

_ORDER_COLUMNS = ("id, user_id, username, subtotal, shipping, total, status, "
                  "payment_method, payment_status, transaction_ref, address, verified, "
                  "created_at, updated_at")


class OrderProcessor:
    def __init__(self, database, catalog, carts):
        self.database = database
        self.catalog = catalog
        self.carts = carts
        self.queue = Queue()
        self.sold = HashMap(256)  # item_id -> units sold in this app
        self._restore()

    def _restore(self):
        """Rebuild the queue and the sales counts after a restart."""
        waiting = Array()
        for row in self.database.query("SELECT id FROM orders WHERE status = ?", ("PENDING",)):
            waiting.push(row[0])
        for order_id in merge_sort(waiting, lambda a, b: a < b):
            self.queue.enqueue(order_id)
        rows = self.database.query(
            "SELECT i.item_id, i.quantity FROM order_items i JOIN orders o "
            "ON o.id = i.order_id WHERE o.status <> ? AND o.status <> ?",
            ("CANCELLED", "PAYMENT_FAILED"))
        for row in rows:
            self.sold.put(row[0], self.sold.get(row[0], 0) + row[1])

    def _event(self, order_id, status, note):
        self.database.run(
            "INSERT INTO order_events (id, order_id, status, note, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (self.database.next_id("events"), order_id, status, note, now()))

    def checkout(self, session, address, method, simulate_failure):
        address = trim(address)
        if text_length(address) < 8 or text_length(address) > 300:
            raise AppError(400, "Enter a delivery address (8 to 300 characters).")
        if method != "card" and method != "wallet" and method != "cod":
            raise AppError(400, "Choose a payment method.")
        user_id = session.user_id
        lines = self.carts.ordered_lines(self.carts.cart_of(user_id))
        if lines.size == 0:
            raise AppError(409, "Your cart is empty.")

        # 1. verify every line before touching anything
        problems = TextBuilder()
        for line in lines:
            product = self.catalog.lookup(line.item_id)
            if product.active != 1:
                problems.add(product.title[0:40] + " is no longer on sale. ")
            elif line.quantity > product.stock:
                problems.add(product.title[0:40] + ": only "
                             + int_to_text(product.stock) + " left. ")
        if problems.pieces.size > 0:
            raise AppError(409, problems.build())

        count, subtotal, shipping = self.carts.totals(user_id)
        total = round2(subtotal + shipping)
        # 2. simulated payment: no card numbers are ever asked for
        declined = simulate_failure and method != "cod"
        if declined:
            status, payment = "PAYMENT_FAILED", "FAILED"
        elif method == "cod":
            status, payment = "PENDING", "COD_PENDING"
        else:
            status, payment = "PENDING", "PAID"
        reference = "TXN-" + secrets.token_hex(6)

        # 3. save everything in one transaction
        self.database.begin()
        try:
            order_id = self.database.next_id("orders")
            self.database.run(
                "INSERT INTO orders (" + _ORDER_COLUMNS + ") VALUES "
                "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (order_id, user_id, session.username, subtotal, shipping, total, status,
                 method, payment, reference, address, 0, now(), now()))
            for line in lines:
                product = self.catalog.lookup(line.item_id)
                self.database.run(
                    "INSERT INTO order_items (order_id, item_id, title, unit_price, quantity) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (order_id, line.item_id, product.title, product.price_min, line.quantity))
                if not declined:
                    changed = self.database.run(
                        "UPDATE products SET stock = stock - ? "
                        "WHERE item_id = ? AND stock >= ?",
                        (line.quantity, line.item_id, line.quantity))
                    if changed != 1:
                        raise AppError(409, "Stock changed during checkout. Try again.")
            if not declined:
                self.database.run("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
            self._event(order_id, status, "Payment " + payment)
            self.database.commit()
        except Exception:
            self.database.rollback()
            raise

        if not declined:
            for line in lines:
                self.catalog.lookup(line.item_id).stock -= line.quantity
                self.sold.put(line.item_id, self.sold.get(line.item_id, 0) + line.quantity)
            self.queue.enqueue(order_id)
            self.carts.clear_after_checkout(user_id)
        return self.get(order_id)

    def _view(self, row):
        order = obj(
            "id", row[0], "username", row[2], "subtotal", row[3], "shipping", row[4],
            "total", row[5], "status", row[6], "payment_method", row[7],
            "payment_status", row[8], "transaction_ref", row[9], "address", row[10],
            "verified", row[11] == 1, "created_at", row[12], "updated_at", row[13])
        items = Array()
        for item in self.database.query(
                "SELECT item_id, title, unit_price, quantity FROM order_items "
                "WHERE order_id = ?", (row[0],)):
            items.push(obj("item_id", item[0], "title", item[1],
                           "unit_price", item[2], "quantity", item[3]))
        order.put("items", items)
        events = Array()
        rows = self.database.query(
            "SELECT id, status, note, created_at FROM order_events WHERE order_id = ?",
            (row[0],))
        for event in merge_sort(rows, lambda a, b: a[0] < b[0]):
            events.push(obj("status", event[1], "note", event[2], "created_at", event[3]))
        order.put("history", events)
        return order

    def _row(self, order_id):
        row = self.database.one(
            "SELECT " + _ORDER_COLUMNS + " FROM orders WHERE id = ?", (order_id,))
        if row is None:
            raise AppError(404, "Order not found.")
        return row

    def get(self, order_id):
        return self._view(self._row(order_id))

    def list_orders(self, user_id=None, limit=50):
        """Newest first. user_id=None lists everybody's orders (admin)."""
        if user_id is None:
            rows = self.database.query("SELECT " + _ORDER_COLUMNS + " FROM orders")
        else:
            rows = self.database.query(
                "SELECT " + _ORDER_COLUMNS + " FROM orders WHERE user_id = ?", (user_id,))
        orders = Array()
        for row in merge_sort(rows, lambda a, b: a[0] > b[0]):
            if orders.size == limit:
                break
            orders.push(self._view(row))
        return orders

    def _set_status(self, order_id, status, payment, note):
        self.database.run(
            "UPDATE orders SET status = ?, payment_status = ?, updated_at = ? WHERE id = ?",
            (status, payment, now(), order_id))
        self._event(order_id, status, note)

    def process_next(self):
        order_id = self.queue.peek()
        if order_id is None:
            raise AppError(409, "No orders are waiting.")
        row = self._row(order_id)
        self._set_status(order_id, "PROCESSING", row[8], "Taken from the queue")
        self.queue.dequeue()
        return self.get(order_id)

    def advance(self, order_id):
        row = self._row(order_id)
        status, payment = row[6], row[8]
        if status == "PROCESSING":
            self._set_status(order_id, "SHIPPED", payment, "Handed to courier")
        elif status == "SHIPPED":
            if payment == "COD_PENDING":
                payment = "PAID"
            self._set_status(order_id, "DELIVERED", payment, "Delivered")
        else:
            raise AppError(409, "Only PROCESSING or SHIPPED orders can move forward. "
                                "Use 'Process next order' for PENDING ones.")
        return self.get(order_id)

    def cancel(self, order_id, user_id=None):
        """user_id is given when a customer cancels (only while PENDING)."""
        row = self._row(order_id)
        status = row[6]
        if user_id is not None and row[1] != user_id:
            raise AppError(404, "Order not found.")
        allowed = status == "PENDING" or (user_id is None and status == "PROCESSING")
        if not allowed:
            raise AppError(409, "This order can no longer be cancelled.")
        items = self.database.query(
            "SELECT item_id, quantity FROM order_items WHERE order_id = ?", (order_id,))
        payment = "REFUNDED" if row[8] == "PAID" else "VOID"
        self.database.begin()
        try:
            for item in items:
                self.database.run(
                    "UPDATE products SET stock = stock + ? WHERE item_id = ?",
                    (item[1], item[0]))
            who = "customer" if user_id is not None else "admin"
            self._set_status(order_id, "CANCELLED", payment, "Cancelled by " + who)
            self.database.commit()
        except Exception:
            self.database.rollback()
            raise
        for item in items:
            product = self.catalog.lookup(item[0])
            if product is not None:
                product.stock += item[1]
            self.sold.put(item[0], self.sold.get(item[0], 0) - item[1])
        self.queue.remove(order_id)
        return self.get(order_id)

    def verify(self, order_id):
        """Recalculate the order from its items and compare with the record."""
        row = self._row(order_id)
        items = self.database.query(
            "SELECT unit_price, quantity FROM order_items WHERE order_id = ?", (order_id,))
        subtotal = 0.0
        for item in items:
            subtotal += item[0] * item[1]
        subtotal = round2(subtotal)
        if items.size == 0 or subtotal != round2(row[3]):
            raise AppError(409, "Check failed: items do not add up to the subtotal.")
        if round2(subtotal + row[4]) != round2(row[5]):
            raise AppError(409, "Check failed: total does not match.")
        if row[8] == "FAILED":
            raise AppError(409, "Check failed: payment was declined.")
        self.database.run("UPDATE orders SET verified = ? WHERE id = ?", (1, order_id))
        return self.get(order_id)
