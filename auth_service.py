"""User Authorization and Session Service.

Sessions live in the database and are cached in our HashMap-based cache, so a
token check is usually O(1). Passwords are salted and hashed with PBKDF2 from
hashlib (security code should never be hand-written).
"""
import hashlib
import secrets
import time

from dsa.text_tools import is_letter_or_digit, text_length, to_lower, trim
from errors import AppError

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "12345678"  # fixed by the assignment; change before real use
SESSION_SECONDS = 8 * 60 * 60


def now():
    return time.time_ns() // 1000000000


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000).hex()


class Session:
    def __init__(self, token, user_id, username, role, expires_at):
        self.token = token
        self.user_id = user_id
        self.username = username
        self.role = role
        self.expires_at = expires_at


class AuthService:
    def __init__(self, database, cache):
        self.database = database
        self.cache = cache

    def register(self, username, password):
        username = to_lower(trim(username))
        size = text_length(username)
        if size < 3 or size > 20:
            raise AppError(400, "Username must be 3 to 20 characters.")
        for ch in username:
            if not is_letter_or_digit(ch) and ch != "_":
                raise AppError(400, "Username may only use letters, numbers and _.")
        password_size = text_length(password)
        if password_size < 8 or password_size > 100:
            raise AppError(400, "Password must be 8 to 100 characters.")
        taken = self.database.one("SELECT id FROM users WHERE username = ?", (username,))
        if username == ADMIN_USERNAME or taken is not None:
            raise AppError(409, "That username is not available.")
        salt = secrets.token_hex(16)
        user_id = self.database.next_id("users")
        self.database.run(
            "INSERT INTO users (id, username, password_hash, salt, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, username, hash_password(password, salt), salt, now()))

    def login(self, username, password):
        username = to_lower(trim(username))
        row = self.database.one(
            "SELECT id, password_hash, salt FROM users WHERE username = ?", (username,))
        if row is None or hash_password(password, row[2]) != row[1]:
            raise AppError(401, "Wrong username or password. New here? Register first.")
        return self._start_session(row[0], username, "customer")

    def admin_login(self, username, password):
        if username != ADMIN_USERNAME or password != ADMIN_PASSWORD:
            raise AppError(401, "Wrong administrator credentials.")
        return self._start_session(0, ADMIN_USERNAME, "admin")

    def _start_session(self, user_id, username, role):
        session = Session(secrets.token_hex(24), user_id, username, role,
                          now() + SESSION_SECONDS)
        self.database.run(
            "INSERT INTO sessions (token, user_id, username, role, expires_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (session.token, user_id, username, role, session.expires_at))
        self.cache.put("session:" + session.token, session)
        return session

    def check_token(self, token):
        """Return the Session for a token, or None if unknown or expired."""
        if token == "":
            return None

        def load():
            row = self.database.one(
                "SELECT token, user_id, username, role, expires_at FROM sessions "
                "WHERE token = ?", (token,))
            if row is None:
                return None
            return Session(row[0], row[1], row[2], row[3], row[4])

        session = self.cache.get_or_load("session:" + token, load)
        if session is not None and session.expires_at <= now():
            self.logout(token)
            return None
        return session

    def logout(self, token):
        self.database.run("DELETE FROM sessions WHERE token = ?", (token,))
        self.cache.invalidate("session:" + token)
