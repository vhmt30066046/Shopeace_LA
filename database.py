"""Database layer: SQLite locally, PostgreSQL (e.g. Neon) when DATABASE_URL is set.

SQL is written once with "?" placeholders. No ORDER BY / COUNT / SUM / MAX is
used: sorting and counting are done by our own code in the logic layer.
"""
import os

from dsa.array import Array
from dsa.text_tools import TextBuilder

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS products (
        item_id TEXT PRIMARY KEY, title TEXT, description TEXT, status TEXT,
        condition_text TEXT, cat_id TEXT, categories TEXT, brand TEXT, currency TEXT,
        price_min DOUBLE PRECISION, price_max DOUBLE PRECISION, discount DOUBLE PRECISION,
        models_count BIGINT, images TEXT, rating_avg DOUBLE PRECISION,
        rating_count BIGINT, comment_count BIGINT, liked_count BIGINT,
        shop_id TEXT, shop_name TEXT, shop_location TEXT, shop_detailed_location TEXT,
        shop_rating DOUBLE PRECISION, shop_follower_count BIGINT, shop_item_count BIGINT,
        is_official_shop INTEGER, is_shopee_verified INTEGER, is_free_shipping INTEGER,
        is_pre_order INTEGER, estimated_days BIGINT, shipping_fee_min DOUBLE PRECISION,
        shop_type TEXT, category_name TEXT, stock BIGINT, active INTEGER)""",
    """CREATE TABLE IF NOT EXISTS users (
        id BIGINT PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT,
        salt TEXT, created_at BIGINT)""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY, user_id BIGINT, username TEXT, role TEXT,
        expires_at BIGINT)""",
    """CREATE TABLE IF NOT EXISTS cart_items (
        user_id BIGINT, item_id TEXT, quantity BIGINT, position BIGINT,
        PRIMARY KEY (user_id, item_id))""",
    """CREATE TABLE IF NOT EXISTS wishlist_items (
        user_id BIGINT, item_id TEXT, position BIGINT,
        PRIMARY KEY (user_id, item_id))""",
    """CREATE TABLE IF NOT EXISTS orders (
        id BIGINT PRIMARY KEY, user_id BIGINT, username TEXT, subtotal DOUBLE PRECISION,
        shipping DOUBLE PRECISION, total DOUBLE PRECISION, status TEXT,
        payment_method TEXT, payment_status TEXT, transaction_ref TEXT,
        address TEXT, verified INTEGER, created_at BIGINT, updated_at BIGINT)""",
    """CREATE TABLE IF NOT EXISTS order_items (
        order_id BIGINT, item_id TEXT, title TEXT, unit_price DOUBLE PRECISION,
        quantity BIGINT, PRIMARY KEY (order_id, item_id))""",
    """CREATE TABLE IF NOT EXISTS order_events (
        id BIGINT PRIMARY KEY, order_id BIGINT, status TEXT, note TEXT,
        created_at BIGINT)""",
    """CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value BIGINT)""",
)

_TABLES = ("products", "users", "sessions", "cart_items", "wishlist_items",
           "orders", "order_items", "order_events", "counters")


class Database:
    def __init__(self, sqlite_path="shopeace.db", url=None):
        if url is None:
            url = os.environ.get("DATABASE_URL", "")
        self.url = url
        self.sqlite_path = sqlite_path
        self.is_postgres = url != ""
        self.in_transaction = False
        self.connection = None
        self._connect()

    def _connect(self):
        if self.is_postgres:
            import psycopg2  # only needed online: pip install psycopg2-binary
            self.driver = psycopg2
            self.connection = psycopg2.connect(self.url)
            self.connection.autocommit = True
        else:
            import sqlite3
            self.driver = sqlite3
            self.connection = sqlite3.connect(
                self.sqlite_path, check_same_thread=False, isolation_level=None)

    def describe(self):
        if self.is_postgres:
            return "PostgreSQL (DATABASE_URL)"
        return "SQLite file " + self.sqlite_path

    def _translate(self, sql):
        if not self.is_postgres:
            return sql
        out = TextBuilder()
        for ch in sql:
            out.add("%s" if ch == "?" else ch)
        return out.build()

    def _cursor_for(self, sql, params):
        sql = self._translate(sql)
        try:
            cursor = self.connection.cursor()
            cursor.execute(sql, params)
            return cursor
        except (self.driver.OperationalError, self.driver.InterfaceError):
            # Neon closes idle connections: reconnect once, never mid-transaction.
            if not self.is_postgres or self.in_transaction:
                raise
            self._connect()
            cursor = self.connection.cursor()
            cursor.execute(sql, params)
            return cursor

    def run(self, sql, params=()):
        """INSERT / UPDATE / DELETE. Returns the number of changed rows."""
        cursor = self._cursor_for(sql, params)
        changed = cursor.rowcount
        cursor.close()
        return changed

    def query(self, sql, params=()):
        """SELECT. Returns an Array of rows; each row is a tuple."""
        cursor = self._cursor_for(sql, params)
        rows = Array()
        while True:
            row = cursor.fetchone()
            if row is None:
                break
            rows.push(row)
        cursor.close()
        return rows

    def one(self, sql, params=()):
        rows = self.query(sql, params)
        if rows.size == 0:
            return None
        return rows.get(0)

    def begin(self):
        self.run("BEGIN")
        self.in_transaction = True

    def commit(self):
        self.run("COMMIT")
        self.in_transaction = False

    def rollback(self):
        self.in_transaction = False
        self.run("ROLLBACK")

    def next_id(self, name):
        """Portable auto-increment for SQLite and PostgreSQL."""
        changed = self.run("UPDATE counters SET value = value + 1 WHERE name = ?", (name,))
        if changed == 0:
            self.run("INSERT INTO counters (name, value) VALUES (?, ?)", (name, 1))
            return 1
        return self.one("SELECT value FROM counters WHERE name = ?", (name,))[0]

    def create_schema(self):
        for statement in _SCHEMA:
            self.run(statement)

    def drop_schema(self):
        for table in _TABLES:
            self.run("DROP TABLE IF EXISTS " + table)

    def close(self):
        self.connection.close()
