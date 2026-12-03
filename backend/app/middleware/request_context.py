import logging
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.logging import request_id_context


logger = logging.getLogger(__name__)


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex

        context_token = request_id_context.set(request_id)

        scope.setdefault("state", {})
        scope["state"]["request_id"] = request_id

        started = perf_counter()
        status_code = 500

        async def send_wrapper(message):

            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

                headers = MutableHeaders(scope=message)

                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"

                if scope["path"].startswith("/api/"):
                    headers.setdefault(
                        "Cache-Control",
                        "no-store",
                    )

            await send(message)

        try:
            await self.app(
                scope,
                receive,
                send_wrapper,
            )

        finally:
            route = scope.get("route")

            route_path = getattr(
                route,
                "path",
                "unmatched",
            )

            logger.info(
                "http_request method=%s route=%s status=%s duration_ms=%s",
                scope["method"],
                route_path,
                status_code,
                round(
                    (perf_counter() - started) * 1000,
                    2,
                ),
            )

            request_id_context.reset(context_token)
