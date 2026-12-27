"""One error shape for the whole API: {"error": {"code", "message", "request_id"}}."""

import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("app.error")


class AppError(Exception):
    """An expected failure whose message is safe to show to the user.

    The details are values for the interface's own wording, such as the size of the file.
    """

    def __init__(self, status: int, code: str, message: str, **details: str | float):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


AI_MESSAGES = {
    "ai_unavailable": "The AI service is not available right now. Try again shortly.",
    "ai_daily_limit": "The AI service has reached its limit for today. Try again tomorrow.",
    "ai_not_configured": "The AI service has not been set up yet.",
}


def ai_failure(code: str) -> AppError:
    """What users read. The provider's own problem stays in the logs and the document list."""
    return AppError(503, code, AI_MESSAGES[code])


def _response(request: Request, status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    body = {"error": {"code": code, "message": message, "request_id": request_id}}
    if details:
        body["error"]["details"] = details
    return JSONResponse(body, status_code=status)


def error_response(request: Request, exc: AppError) -> JSONResponse:
    return _response(request, exc.status, exc.code, exc.message, exc.details)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def app_error(request: Request, exc: AppError):
        return error_response(request, exc)

    @app.exception_handler(StarletteHTTPException)
    def http_error(request: Request, exc: StarletteHTTPException):
        return _response(request, exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    def validation_error(request: Request, exc: RequestValidationError):
        # FastAPI's default response repeats the submitted values, which could
        # include a password. Name only the fields.
        fields = sorted({".".join(str(p) for p in e["loc"][1:]) or "body" for e in exc.errors()})
        return _response(request, 422, "invalid_request", "Check these fields: " + ", ".join(fields))

    @app.exception_handler(OperationalError)
    def database_error(request: Request, exc: OperationalError):
        log.error("database unavailable", extra={"error_type": type(exc.orig).__name__})
        return _response(request, 503, "database_unavailable", "The service is temporarily unavailable.")

    @app.exception_handler(Exception)
    def unexpected_error(request: Request, exc: Exception):
        # Where it happened and the kind of error, but not its message, which could repeat a user's words.
        trace = [f"{f.filename}:{f.lineno} {f.name}" for f in traceback.extract_tb(exc.__traceback__)[-8:]]
        log.error("unhandled error", extra={"error_type": type(exc).__name__, "trace": trace})
        return _response(request, 500, "internal_error", "Something went wrong. Quote the request ID.")
