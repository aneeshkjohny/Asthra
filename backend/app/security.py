"""Trust boundary for a single-user server that listens on loopback only.

Three rules, applied to every HTTP request before any route runs:
  1. The Host header must name this machine (stops DNS rebinding).
  2. An Origin header, if present, must be the app's own origin.
     This rejects other websites and sandboxed frames (Origin: null).
  3. API requests the browser labels cross-site or same-site are refused.

Written as plain ASGI, not BaseHTTPMiddleware, so that closing the browser tab
still cancels a streaming reply.
"""
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _host_name(host_header: str) -> str:
    return (urlsplit("//" + host_header).hostname or "").lower()


def rejection_reason(headers: Headers, path: str) -> str:
    """Return why the request must be refused, or "" if it is allowed."""
    host = headers.get("host", "")
    if _host_name(host) not in LOOPBACK_HOSTS:
        return "Host not allowed"
    origin = headers.get("origin")
    if origin is not None and urlsplit(origin).netloc.lower() != host.lower():
        return "Cross-origin requests are not allowed"
    if path.startswith("/api/") and headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return "Cross-origin requests are not allowed"
    return ""


# Sent with every page. No script-src/default-src on purpose: artifact preview frames
# inherit this policy, and they need inline script. frame-src stops such a frame from
# navigating to another website (which would otherwise leak data in the URL).
SECURITY_HEADERS = {
    "content-security-policy": (
        "img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'; frame-src 'self'; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
}


class LocalOnlyGuard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            reason = rejection_reason(Headers(scope=scope), scope["path"])
            if reason:
                await JSONResponse({"detail": reason}, status_code=403)(scope, receive, send)
                return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    if name not in headers:  # a route may set a stricter one
                        headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)
