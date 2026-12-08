"""One error type that carries an HTTP status and a message for the user."""


class AppError(Exception):
    def __init__(self, status, message):
        Exception.__init__(self, message)
        self.status = status
        self.message = message
