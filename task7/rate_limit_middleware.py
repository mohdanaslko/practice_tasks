"""
Rate Limiting Middleware for Python WSGI/ASGI applications.
Supports Flask, Django, FastAPI, and raw WSGI.
"""

import time
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Tuple
from functools import wraps


# ---------------------------------------------------------------------------
# Core data structures
# ---------------------------------------------------------------------------

@dataclass
class WindowState:
    """Tracks request count and window metadata for a single IP."""
    count: int = 0
    window_start: float = field(default_factory=time.time)

    def reset(self, now: float) -> None:
        self.count = 0
        self.window_start = now


@dataclass
class RateLimitConfig:
    """Configuration for the rate limiter."""
    max_requests: int = 100          # max requests allowed per window
    window_ms: int = 60_000          # window duration in milliseconds
    key_func: Optional[Callable] = None   # custom IP extractor
    skip_func: Optional[Callable] = None  # callable(request) -> bool to bypass
    on_limit_exceeded: Optional[Callable] = None  # custom 429 handler

    @property
    def window_seconds(self) -> float:
        return self.window_ms / 1000.0


# ---------------------------------------------------------------------------
# In-memory store (thread-safe, memory-efficient with TTL cleanup)
# ---------------------------------------------------------------------------

class InMemoryStore:
    """
    Thread-safe IP → WindowState store.

    Memory efficiency: a background-style cleanup removes entries whose
    windows expired more than one full window ago, so stale IPs don't
    accumulate indefinitely.
    """

    def __init__(self, window_seconds: float) -> None:
        self._data: Dict[str, WindowState] = {}
        self._lock = threading.Lock()
        self._window_seconds = window_seconds
        self._last_cleanup = time.time()
        self._cleanup_interval = max(window_seconds * 2, 60.0)

    # ------------------------------------------------------------------
    def get_or_create(self, key: str) -> WindowState:
        with self._lock:
            self._maybe_cleanup()
            if key not in self._data:
                self._data[key] = WindowState(window_start=time.time())
            return self._data[key]

    def increment(self, key: str) -> Tuple[int, float, float]:
        """
        Atomically increment the request counter for *key*.

        Returns (new_count, window_start, reset_timestamp).
        Resets the window automatically if it has expired.
        """
        now = time.time()
        with self._lock:
            self._maybe_cleanup()
            state = self._data.setdefault(key, WindowState(window_start=now))

            if now - state.window_start >= self._window_seconds:
                state.reset(now)

            state.count += 1
            reset_at = state.window_start + self._window_seconds
            return state.count, state.window_start, reset_at

    # ------------------------------------------------------------------
    def _maybe_cleanup(self) -> None:
        """Remove expired entries (called while lock is already held)."""
        now = time.time()
        if now - self._last_cleanup < self._cleanup_interval:
            return
        cutoff = now - self._window_seconds * 2
        expired = [k for k, v in self._data.items() if v.window_start < cutoff]
        for k in expired:
            del self._data[k]
        self._last_cleanup = now

    @property
    def tracked_ips(self) -> int:
        with self._lock:
            return len(self._data)


# ---------------------------------------------------------------------------
# Header builder
# ---------------------------------------------------------------------------

def build_rate_limit_headers(
    limit: int,
    remaining: int,
    reset_timestamp: float,
    retry_after: Optional[float] = None,
) -> Dict[str, str]:
    headers = {
        "X-RateLimit-Limit": str(limit),
        "X-RateLimit-Remaining": str(max(remaining, 0)),
        "X-RateLimit-Reset": str(int(reset_timestamp)),
    }
    if retry_after is not None:
        headers["Retry-After"] = str(int(retry_after))
    return headers


# ---------------------------------------------------------------------------
# IP extraction helpers
# ---------------------------------------------------------------------------

def default_key_func(environ: dict) -> str:
    """Extract client IP from WSGI environ, respecting common proxy headers."""
    for header in ("HTTP_X_FORWARDED_FOR", "HTTP_X_REAL_IP"):
        value = environ.get(header)
        if value:
            return value.split(",")[0].strip()
    return environ.get("REMOTE_ADDR", "unknown")


# ---------------------------------------------------------------------------
# WSGI Middleware
# ---------------------------------------------------------------------------

class RateLimitMiddleware:
    """
    WSGI middleware that enforces per-IP rate limits.

    Usage (Flask / any WSGI app):

        from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

        app.wsgi_app = RateLimitMiddleware(
            app.wsgi_app,
            RateLimitConfig(max_requests=100, window_ms=60_000)
        )
    """

    def __init__(self, app: Callable, config: Optional[RateLimitConfig] = None) -> None:
        self.app = app
        self.config = config or RateLimitConfig()
        self._store = InMemoryStore(self.config.window_seconds)

    # ------------------------------------------------------------------
    def __call__(self, environ: dict, start_response: Callable) -> any:
        key_func = self.config.key_func or default_key_func
        client_ip = key_func(environ)

        # Optional skip (e.g. health-check routes)
        if self.config.skip_func and self.config.skip_func(environ):
            return self.app(environ, start_response)

        count, _window_start, reset_at = self._store.increment(client_ip)
        remaining = self.config.max_requests - count
        headers = build_rate_limit_headers(
            limit=self.config.max_requests,
            remaining=remaining,
            reset_timestamp=reset_at,
            retry_after=(reset_at - time.time()) if remaining < 0 else None,
        )

        if count > self.config.max_requests:
            return self._reject(environ, start_response, headers)

        # Inject headers into the downstream response
        def patched_start_response(status, response_headers, exc_info=None):
            for k, v in headers.items():
                response_headers.append((k, v))
            return start_response(status, response_headers, exc_info)

        return self.app(environ, patched_start_response)

    # ------------------------------------------------------------------
    def _reject(self, environ, start_response, headers: dict):
        if self.config.on_limit_exceeded:
            return self.config.on_limit_exceeded(environ, start_response, headers)

        body = b'{"error": "Too Many Requests", "message": "Rate limit exceeded"}'
        response_headers = list(headers.items()) + [
            ("Content-Type", "application/json"),
            ("Content-Length", str(len(body))),
        ]
        start_response("429 Too Many Requests", response_headers)
        return [body]

    @property
    def store(self) -> InMemoryStore:
        return self._store


# ---------------------------------------------------------------------------
# Convenience factory  (mirrors Express-style API)
# ---------------------------------------------------------------------------

def rate_limit(window_ms: int = 60_000, max: int = 100, **kwargs) -> RateLimitConfig:
    """
    Express-style factory for RateLimitConfig.

        cfg = rate_limit(windowMs=60_000, max=100)
        app.wsgi_app = RateLimitMiddleware(app.wsgi_app, cfg)
    """
    # Accept camelCase alias used in Express-style calls: rate_limit(windowMs=…)
    if "windowMs" in kwargs:
        window_ms = kwargs.pop("windowMs")
    return RateLimitConfig(max_requests=max, window_ms=window_ms, **kwargs)


# ---------------------------------------------------------------------------
# Flask decorator (alternative usage pattern)
# ---------------------------------------------------------------------------

def flask_rate_limit(max_requests: int = 100, window_ms: int = 60_000):
    """
    Per-route decorator for Flask views.

        @app.route("/api/data")
        @flask_rate_limit(max_requests=10, window_ms=5000)
        def data():
            return jsonify({"ok": True})
    """
    from flask import request, jsonify, g

    config = RateLimitConfig(max_requests=max_requests, window_ms=window_ms)
    store = InMemoryStore(config.window_seconds)

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            client_ip = (
                request.headers.get("X-Forwarded-For", request.remote_addr)
                .split(",")[0]
                .strip()
            )
            count, _, reset_at = store.increment(client_ip)
            remaining = max_requests - count
            headers = build_rate_limit_headers(max_requests, remaining, reset_at)

            if count > max_requests:
                resp = jsonify({"error": "Too Many Requests"})
                resp.status_code = 429
                for k, v in headers.items():
                    resp.headers[k] = v
                headers["Retry-After"] = str(int(reset_at - time.time()))
                return resp

            response = f(*args, **kwargs)

            # Attach headers to Flask response
            from flask import make_response
            resp = make_response(response)
            for k, v in headers.items():
                resp.headers[k] = v
            return resp

        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# FastAPI / Starlette middleware
# ---------------------------------------------------------------------------

class ASGIRateLimitMiddleware:
    """
    ASGI middleware compatible with FastAPI / Starlette.

        app.add_middleware(ASGIRateLimitMiddleware, max_requests=100, window_ms=60_000)
    """

    def __init__(self, app, max_requests: int = 100, window_ms: int = 60_000) -> None:
        self.app = app
        self.config = RateLimitConfig(max_requests=max_requests, window_ms=window_ms)
        self._store = InMemoryStore(self.config.window_seconds)

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client_ip = self._extract_ip(scope)
        count, _, reset_at = self._store.increment(client_ip)
        remaining = self.config.max_requests - count
        rl_headers = build_rate_limit_headers(
            self.config.max_requests, remaining, reset_at,
            retry_after=(reset_at - time.time()) if remaining < 0 else None,
        )

        if count > self.config.max_requests:
            await self._reject(send, rl_headers)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                extra = [(k.lower().encode(), v.encode()) for k, v in rl_headers.items()]
                message = {**message, "headers": list(message.get("headers", [])) + extra}
            await send(message)

        await self.app(scope, receive, send_with_headers)

    def _extract_ip(self, scope: dict) -> str:
        headers = dict(scope.get("headers", []))
        for h in (b"x-forwarded-for", b"x-real-ip"):
            val = headers.get(h)
            if val:
                return val.decode().split(",")[0].strip()
        client = scope.get("client")
        return client[0] if client else "unknown"

    async def _reject(self, send, headers: dict) -> None:
        body = b'{"error": "Too Many Requests"}'
        await send({
            "type": "http.response.start",
            "status": 429,
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()]
                      + [(b"content-type", b"application/json"),
                         (b"content-length", str(len(body)).encode())],
        })
        await send({"type": "http.response.body", "body": body})