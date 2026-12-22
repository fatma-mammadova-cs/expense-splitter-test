"""Custom exceptions used by the Expense Splitter."""


class ExpenseSplitterError(Exception):
    """Base class for all application errors."""

    status_code = 400


class ValidationError(ExpenseSplitterError):
    """The user sent invalid data (HTTP 400)."""

    status_code = 400


class NotFoundError(ExpenseSplitterError):
    """The requested group or object does not exist (HTTP 404)."""

    status_code = 404


class AuthError(ExpenseSplitterError):
    """The user is not logged in or the password is wrong (HTTP 401)."""

    status_code = 401
