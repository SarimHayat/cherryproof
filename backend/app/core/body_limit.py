"""Rejects oversized requests before the body is read or written to disk."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            length = headers.get(b"content-length", b"0")
            if b"transfer-encoding" in headers:
                # Without a declared size there is nothing to check. Browsers always send one.
                response = JSONResponse({"detail": "Send a Content-Length header."}, 411)
                return await response(scope, receive, send)
            if not length.isdigit() or int(length) > self.max_bytes:
                response = JSONResponse({"detail": "This upload is too large."}, 413)
                return await response(scope, receive, send)
        await self.app(scope, receive, send)
