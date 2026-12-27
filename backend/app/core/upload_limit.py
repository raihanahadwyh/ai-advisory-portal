"""Refuses an oversized upload from its stated length, before its body is stored on disk.

A request can hide or misstate its length, so the file itself is measured again in store_upload().
"""

import math

from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings
from app.core.errors import AppError, error_response

MB = 1024 * 1024
_FORM_FIELDS = 16 * 1024  # room for the title and the other fields around the file


def too_large(size_bytes: int) -> AppError:
    maximum = get_settings().max_upload_mb
    size = math.ceil(size_bytes / MB * 10) / 10  # rounded up, so it never looks equal to the maximum
    return AppError(413, "too_large", f"The file is {size:g} MB and the maximum is {maximum} MB.", mb=size, max=maximum)


class UploadLimitMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"] == "/api/documents":
            request = Request(scope)
            stated = request.headers.get("content-length", "")
            if stated.isdigit() and int(stated) > get_settings().max_upload_mb * MB + _FORM_FIELDS:
                await error_response(request, too_large(int(stated)))(scope, receive, send)
                return
        await self.app(scope, receive, send)
