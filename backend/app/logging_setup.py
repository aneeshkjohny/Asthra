"""Logging that says what happened and never what was said.

Nothing logged may hold message text, file names or contents, prompts, tool
arguments or results, or query strings. Exception messages can quote any of
those, so an exception is logged by its type and where it was raised.
"""
import contextvars
import logging
import secrets
import time
import traceback

from starlette.datastructures import MutableHeaders
from starlette.requests import ClientDisconnect
from starlette.responses import JSONResponse

from . import config
from .security import SECURITY_HEADERS

request_id = contextvars.ContextVar("asthra_request_id", default="-")
log = logging.getLogger("asthra")


def _add_request_id(record: logging.LogRecord) -> bool:
    record.request_id = request_id.get()
    return True


def setup() -> None:
    """Write the app's log lines to stderr, at the level in ASTHRA_LOG_LEVEL."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(message)s"))
    log.handlers = [handler]
    log.filters = [_add_request_id]
    level = logging.getLevelName(config.LOG_LEVEL.upper())
    log.setLevel(level if isinstance(level, int) else logging.INFO)


def where(exc: BaseException) -> str:
    """The exception and its causes: type and traceback, without their messages."""
    lines: list[str] = []
    seen: set[int] = set()
    pending = [exc]
    while pending:
        e = pending.pop(0)
        if id(e) in seen:
            continue
        seen.add(id(e))
        lines.append(f"{type(e).__name__}, raised from:\n" + "".join(
            traceback.format_list(traceback.extract_tb(e.__traceback__))).rstrip())
        pending.extend(getattr(e, "exceptions", ()))  # the members of an exception group
        cause = e.__cause__ or (None if e.__suppress_context__ else e.__context__)
        if cause:
            pending.append(cause)
    return "\n".join(lines)


class RequestLog:
    """Give each request an ID, log one line for it, and answer unexpected errors.

    Plain ASGI, not BaseHTTPMiddleware, so that closing the tab still cancels a reply.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        this_request = secrets.token_hex(6)
        token = request_id.set(this_request)
        started = time.perf_counter()
        status = None

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = this_request
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except ClientDisconnect:
            log.info("The browser went away before the response was complete")
        except Exception as e:
            log.error("Unexpected error. %s", where(e))
            if status is None:  # otherwise the response has started, and just ends here
                detail = f"Something went wrong (request ID {this_request}). The server log has the details."
                response = JSONResponse({"detail": detail}, 500, headers=SECURITY_HEADERS)
                await response(scope, receive, send_with_id)
        finally:
            # The route's template, not the address: an address can hold names and search terms.
            route = getattr(scope.get("route"), "path", None)
            if not route:
                route = f"{scope['root_path']}/…" if scope.get("root_path") else "(no route)"
            log.info("%s %s -> %s in %.3fs", scope["method"], route, status, time.perf_counter() - started)
            request_id.reset(token)
