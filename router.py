"""Custom router: patterns like '/api/orders/:id/cancel'."""
from dsa.array import Array
from dsa.text_tools import split_by


class Route:
    def __init__(self, method, pattern, role, handler):
        self.method = method
        self.role = role  # None = public, "customer" or "admin", "any"
        self.handler = handler
        self.parts = Array()
        for part in split_by(pattern, "/"):
            if part != "":
                self.parts.push(part)

    def match(self, method, segments):
        """Return the Array of ':' values if this route fits, else None."""
        if method != self.method or segments.size != self.parts.size:
            return None
        values = Array(2)
        i = 0
        while i < self.parts.size:
            part = self.parts.get(i)
            if part[0] == ":":
                values.push(segments.get(i))
            elif part != segments.get(i):
                return None
            i += 1
        return values


class Router:
    def __init__(self):
        self.routes = Array(32)

    def add(self, method, pattern, role, handler):
        self.routes.push(Route(method, pattern, role, handler))

    def lookup(self, method, segments):
        for route in self.routes:
            values = route.match(method, segments)
            if values is not None:
                return route, values
        return None, None
