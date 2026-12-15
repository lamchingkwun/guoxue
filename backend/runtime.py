"""Visitor context for HTTP and WebSocket requests, including streamed responses."""

import re
import time
from threading import Lock

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.config import Settings
from backend.storage.visitor import visitor_scope


_CLIENT_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_BODY_LIMITS = {"/api/app/backup/import": 16 * 1024**2, "/api/sync/vault": 24 * 1024**2}


class MinuteQuota:
    """One bounded set of counters per worker. The daily online quota lives in SQLite."""

    def __init__(self):
        self._lock = Lock()
        self._next_prune = 0
        self._counts: dict[str, tuple[int, int]] = {}

    def retry_after(self, key: str, limit: int) -> int:
        now = int(time.monotonic())
        with self._lock:
            if now >= self._next_prune:
                self._counts = {k: v for k, v in self._counts.items() if v[0] > now}
                self._next_prune = now + 60
            expires, count = self._counts.get(key, (0, 0))
            if expires <= now:
                expires, count = now + 60, 0
            if count >= limit or (key not in self._counts and len(self._counts) >= 50_000):
                return expires - now
            self._counts[key] = (expires, count + 1)
        return 0


class RequestPolicy:
    def __init__(self, app: ASGIApp, settings: Settings):
        self.app = app
        self.settings = settings
        self.requests = MinuteQuota()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        path = scope["path"].rstrip("/")
        api = path.startswith("/api/")
        websocket = scope["type"] == "websocket"

        async def send_response(message: Message):
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                response_headers["X-Content-Type-Options"] = "nosniff"
                response_headers["Referrer-Policy"] = "no-referrer"
                response_headers["X-Frame-Options"] = "DENY"
                response_headers["Content-Security-Policy"] = "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
                if api:
                    response_headers["Cache-Control"] = "no-store, no-transform"
            await send(message)

        async def reject(status: int, reason: str, retry: int = 0):
            if websocket:
                await send({"type": "websocket.close", "code": 1008})
                return
            extra = {"Retry-After": str(retry)} if retry else {}
            error = JSONResponse({"detail": reason}, status_code=status, headers=extra)
            await error(scope, receive, send_response)

        raw = headers.get("X-Client-Id", "").strip()
        needs_id = path.startswith((
            "/api/app/", "/api/actions/", "/api/sessions/", "/api/mock-db", "/api/tools/",
            "/api/moods", "/api/chat/", "/api/bootstrap", "/ws",
        )) and path not in {"/api/tools/cities", "/api/tools/solar-term"}
        needs_id |= path.startswith("/api/shares") and scope.get("method") != "GET"
        if (raw and not _CLIENT_ID.fullmatch(raw)) or (
            self.settings.public and needs_id and raw in {"", "default"}
        ):
            await reject(400, "请提供有效的浏览器标识 X-Client-Id。")
            return
        if self.settings.public and (api or websocket) and path not in {"/api/health", "/api/ready"}:
            peer = (scope.get("client") or ("unknown",))[0]
            cooldown = self.requests.retry_after(peer, self.settings.requests_per_minute)
            if cooldown:
                await reject(429, "请求过于频繁，请稍后再试。", cooldown)
                return
        if websocket:
            origin = headers.get("origin")
            if origin and origin not in self.settings.allowed_origins and origin not in {
                f"https://{headers.get('host')}", f"http://{headers.get('host')}"
            }:
                await reject(403, "来源不受支持。")
                return

        inbound = receive
        if api and scope.get("method") in {"POST", "PUT", "PATCH"}:
            limit = _BODY_LIMITS.get(path, 2 * 1024**2)
            declared = headers.get("content-length", "0")
            if not declared.isdecimal() or len(declared) > 12 or int(declared) > limit:
                await reject(413, "请求体过大，请减小文件或消息。")
                return
            # Streaming uploads may omit Content-Length. Enforce the same bound on actual bytes.
            data = bytearray()
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return
                chunk = event.get("body", b"")
                if len(data) + len(chunk) > limit:
                    await reject(413, "请求体过大，请减小文件或消息。")
                    return
                data.extend(chunk)
                if not event.get("more_body"):
                    break
            body: bytes | None = bytes(data)
            data.clear()

            async def replay() -> Message:
                nonlocal body
                if body is None:
                    return await receive()
                message = {"type": "http.request", "body": body, "more_body": False}
                body = None
                return message

            inbound = replay
        with visitor_scope(raw or "default"):
            await self.app(scope, inbound, send_response)
