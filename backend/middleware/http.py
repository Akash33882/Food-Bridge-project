import time
from collections import defaultdict, deque
from ipaddress import ip_address

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from ..config import API, MAX_DOCUMENT, ON_RENDER, PUBLIC_URL, SECURE_COOKIE, origin_for_host


def client_address(request):
    if ON_RENDER:
        # Render's Cloudflare ingress overwrites this single-IP header.
        try:
            return str(ip_address(request.headers.get("cf-connecting-ip", "")))
        except ValueError:
            pass
    return request.client.host if request.client else "unknown"


class RequestProtection(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.limits = defaultdict(deque)
        self.last_cleanup = 0

    async def dispatch(self, request, call_next):
        origin = origin_for_host(request.headers.get("host", ""))
        if origin and ON_RENDER:
            # Render terminates TLS at its edge. The validated public host determines the scheme.
            request.scope["scheme"] = "https"
        path = request.url.path
        response = self.check(request, path, origin)
        if response is None:
            response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(self), camera=(self), microphone=()"
        websocket = (origin or PUBLIC_URL).replace("https:", "wss:", 1).replace("http:", "ws:", 1)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' blob: data: https://tile.openstreetmap.org; font-src 'self'; "
            f"connect-src 'self' {websocket} https://tile.openstreetmap.org; frame-ancestors 'none'; object-src 'none'; "
            "base-uri 'none'; form-action 'self'"
        )
        if SECURE_COOKIE:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if path.startswith(("/assets/", "/vendor/")):
            response.headers["Cache-Control"] = "public, max-age=3600"
        elif path.startswith(("/js/", "/css/", "/translations/")):
            response.headers["Cache-Control"] = "no-cache"
        else:
            response.headers["Cache-Control"] = "no-store"
        return response

    def check(self, request, path, origin):
        def reject(status, message):
            return JSONResponse({"detail": message}, status_code=status)
        if origin is None:
            return reject(400, "Open Food Bridge using the configured backend address.")
        if request.method in {"GET", "HEAD", "OPTIONS"} or not path.startswith(API):
            return None
        request_origin = request.headers.get("origin")
        if (request_origin is not None and request_origin != origin) or request.headers.get("sec-fetch-site") == "cross-site":
            return reject(403, "This request did not originate from Food Bridge.")
        if request.headers.get("x-food-bridge") != "1":
            return reject(403, "The request is missing its Food Bridge security header.")
        length = request.headers.get("content-length")
        if length is None and not request.headers.get("transfer-encoding"):
            length = "0"
        if length is None or not length.isdecimal():
            return reject(411, "Specify the size of the request body.")
        max_size = MAX_DOCUMENT + 64 * 1024 if "multipart/form-data" in request.headers.get("content-type", "") else 64 * 1024
        if int(length) > max_size:
            return reject(413, "The request exceeds the upload limit.")
        epoch = time.monotonic()
        if epoch - self.last_cleanup > 60:
            self.limits = defaultdict(deque, {key: queue for key, queue in self.limits.items() if queue and epoch - queue[-1] < 60})
            self.last_cleanup = epoch
        restrictive = path in {API + "/auth/login", API + "/auth/register", API + "/auth/recovery", API + "/auth/reset"}
        key = (client_address(request), path if restrictive else "mutations")
        queue = self.limits[key]
        while queue and epoch - queue[0] >= 60:
            queue.popleft()
        if len(queue) >= (10 if restrictive else 160):
            return reject(429, "Too many requests. Wait a minute and try again.")
        queue.append(epoch)
        return None
