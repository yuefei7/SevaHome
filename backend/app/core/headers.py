from urllib.parse import urlsplit

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings
from app.services.esewa_service import FORM_HOSTS


def _content_policy() -> str:
    """What a page may load. If someone ever got a script into a page, the browser would
    not run it."""
    # Older iPhones do not count a WebSocket as part of 'self'.
    host = urlsplit(get_settings().site_url).netloc
    forms = " ".join(["'self'", *(FORM_HOSTS if get_settings().test_payments else ())])
    return "; ".join(
        [
            "default-src 'self'",
            f"connect-src 'self' wss://{host}",
            "img-src 'self' blob: data:",  # blob: is an ID picture that an admin opened
            "font-src 'self' data:",  # Vite puts small font files inside the CSS
            "object-src 'none'",
            "base-uri 'none'",
            f"form-action {forms}",
            "frame-ancestors 'none'",
        ]
    )


class SecurityHeaders:
    """Adds the headers that switch on the browser's own protection to every response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",  # no other site can show this one inside its own
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        }
        if get_settings().cookie_secure:
            # The site is on HTTPS, so browsers should never try it without.
            self.headers["Strict-Transport-Security"] = "max-age=31536000"
        self.policy = _content_policy()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(self.headers)
                # FastAPI's own documentation page loads its scripts from another site.
                if scope["path"] not in ("/docs", "/redoc"):
                    headers["Content-Security-Policy"] = self.policy
            await send(message)

        await self.app(scope, receive, send_with_headers)
