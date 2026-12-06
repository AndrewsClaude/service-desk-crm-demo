from typing import Any


class AppError(Exception):
    status_code = 400
    default_code = "bad_request"

    def __init__(
        self,
        code: str | None = None,
        message: str = "Некорректный запрос",
        details: Any = None,
        status_code: int | None = None,
    ) -> None:
        self.code = code or self.default_code
        self.message = message
        self.details = details
        if status_code is not None:
            self.status_code = status_code
        super().__init__(message)


class BadRequest(AppError):
    status_code = 400
    default_code = "validation_failed"


class Unauthorized(AppError):
    status_code = 401
    default_code = "unauthorized"


class Forbidden(AppError):
    status_code = 403
    default_code = "forbidden"


class NotFound(AppError):
    status_code = 404
    default_code = "not_found"


class Conflict(AppError):
    status_code = 409
    default_code = "conflict"
