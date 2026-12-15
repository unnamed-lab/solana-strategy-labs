"""One error shape for every route.

The frontend validates `ApiErrorSchema` on every failure, so a route that raises
outside this shape is an error the screen cannot show. A refusal names the field
it came from, because a bare 422 leaves the user guessing which of twenty inputs
was wrong.

Nothing here echoes a secret, a path or a stack trace: the message is written for
the person who sent the request.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

__all__ = ["ApiError", "api_error_handler", "error_body", "validation_error_handler"]

FieldErrors = list[dict[str, str]]


class ApiError(Exception):
    """A refusal the caller can act on."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        field_errors: FieldErrors | None = None,
        *,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field_errors = field_errors
        self.retry_after = retry_after


def error_body(
    code: str,
    message: str,
    field_errors: FieldErrors | None = None,
) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if field_errors:
        error["field_errors"] = field_errors
    return {"error": error}


async def api_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, ApiError):
        raise exc
    return JSONResponse(
        status_code=exc.status_code,
        headers={"Retry-After": str(exc.retry_after)} if exc.retry_after else None,
        content=error_body(exc.code, exc.message, exc.field_errors),
    )


def _path(location: tuple[object, ...]) -> str:
    """`("body", "strategy", "entry")` reads as `strategy.entry` to the caller."""
    return ".".join(str(part) for part in location if part != "body")


async def validation_error_handler(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        raise exc
    field_errors: FieldErrors = [
        {
            "path": _path(tuple(error.get("loc", ()))),
            "message": str(error.get("msg", "invalid")),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=error_body(
            "validation_error",
            "The request body is not valid. Each field below says why.",
            field_errors,
        ),
    )
