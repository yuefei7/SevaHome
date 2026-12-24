class AppError(Exception):
    """A business-rule failure that main.py turns into an HTTP response."""

    status_code = 400

    def __init__(self, detail: str | list[dict]):
        self.detail = detail
        super().__init__(str(detail))


class UnauthorizedError(AppError):
    status_code = 401


class ForbiddenError(AppError):
    status_code = 403


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    """The request is fine, but not in the current state of the data."""

    status_code = 409


class UnavailableError(AppError):
    """Something the feature depends on is not set up or not working."""

    status_code = 503


class InvalidFieldError(AppError):
    """A value that only a business rule can reject. Same shape as FastAPI's 422 errors."""

    status_code = 422

    def __init__(self, field: str, message: str):
        super().__init__([{"loc": ["body", field], "msg": message, "type": "value_error"}])


class FieldConflictError(AppError):
    """A value that must be unique is taken. Same shape as FastAPI's 422 errors,
    so the frontend can show both kinds next to the field they belong to."""

    status_code = 409

    def __init__(self, field: str, message: str):
        super().__init__([{"loc": ["body", field], "msg": message, "type": "conflict"}])
