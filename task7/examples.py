"""
Usage Examples for rate_limit_middleware
========================================

1. Flask – global WSGI middleware
2. Flask – per-route decorator
3. FastAPI / Starlette – ASGI middleware
4. Raw WSGI application
5. Custom IP extractor (API-key based)
6. Custom 429 response
7. Whitelist / skip certain routes
"""

# ---------------------------------------------------------------------------
# 1. Flask – global middleware (Express-style)
# ---------------------------------------------------------------------------

def example_flask_global():
    """
    Mirrors the demo usage from the spec:

        app.use(rateLimit({ windowMs: 60000, max: 100 }));
    """
    from flask import Flask, jsonify
    from rate_limit_middleware import RateLimitMiddleware, rate_limit

    app = Flask(__name__)

    # ✅ Express-style one-liner
    app.wsgi_app = RateLimitMiddleware(
        app.wsgi_app,
        rate_limit(windowMs=60_000, max=100)
    )

    @app.route("/api/data")
    def data():
        return jsonify({"message": "Hello!"})

    return app


# ---------------------------------------------------------------------------
# 2. Flask – per-route decorator with tighter limits
# ---------------------------------------------------------------------------

def example_flask_decorator():
    from flask import Flask, jsonify
    from rate_limit_middleware import flask_rate_limit

    app = Flask(__name__)

    @app.route("/api/public")
    @flask_rate_limit(max_requests=100, window_ms=60_000)
    def public():
        return jsonify({"tier": "public"})

    @app.route("/api/premium")
    @flask_rate_limit(max_requests=1000, window_ms=60_000)
    def premium():
        return jsonify({"tier": "premium"})

    @app.route("/api/strict")
    @flask_rate_limit(max_requests=5, window_ms=10_000)   # 5 req / 10 s
    def strict():
        return jsonify({"tier": "strict"})

    return app


# ---------------------------------------------------------------------------
# 3. FastAPI / Starlette
# ---------------------------------------------------------------------------

def example_fastapi():
    try:
        from fastapi import FastAPI
        from fastapi.responses import JSONResponse
    except ImportError:
        print("pip install fastapi uvicorn  to run this example")
        return

    from rate_limit_middleware import ASGIRateLimitMiddleware

    app = FastAPI()

    app.add_middleware(
        ASGIRateLimitMiddleware,
        max_requests=100,
        window_ms=60_000,
    )

    @app.get("/items")
    async def list_items():
        return {"items": [1, 2, 3]}

    return app


# ---------------------------------------------------------------------------
# 4. Raw WSGI
# ---------------------------------------------------------------------------

def example_raw_wsgi():
    from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

    def my_api(environ, start_response):
        start_response("200 OK", [("Content-Type", "application/json")])
        return [b'{"status":"ok"}']

    cfg = RateLimitConfig(max_requests=50, window_ms=30_000)
    return RateLimitMiddleware(my_api, cfg)


# ---------------------------------------------------------------------------
# 5. Rate-limit by API key instead of IP
# ---------------------------------------------------------------------------

def example_api_key_limiting():
    from flask import Flask, jsonify, request
    from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

    def key_by_api_key(environ):
        """Use the X-API-Key header as the rate-limit key."""
        for h in ("HTTP_X_API_KEY", "HTTP_AUTHORIZATION"):
            val = environ.get(h)
            if val:
                return val[:32]            # truncate for safety
        # fall back to IP so anonymous callers are still limited
        return environ.get("REMOTE_ADDR", "anonymous")

    app = Flask(__name__)

    cfg = RateLimitConfig(
        max_requests=200,
        window_ms=60_000,
        key_func=key_by_api_key,
    )
    app.wsgi_app = RateLimitMiddleware(app.wsgi_app, cfg)

    @app.route("/api/resource")
    def resource():
        return jsonify({"data": "..."})

    return app


# ---------------------------------------------------------------------------
# 6. Custom 429 JSON body with problem+json content-type
# ---------------------------------------------------------------------------

def example_custom_rejection():
    import json
    from flask import Flask, jsonify
    from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

    def my_429_handler(environ, start_response, headers):
        body = json.dumps({
            "type": "https://httpstatuses.io/429",
            "title": "Too Many Requests",
            "detail": "You have exceeded your request quota. Please slow down.",
            "reset": int(headers.get("X-RateLimit-Reset", 0)),
        }).encode()
        response_headers = list(headers.items()) + [
            ("Content-Type", "application/problem+json"),
            ("Content-Length", str(len(body))),
        ]
        start_response("429 Too Many Requests", response_headers)
        return [body]

    app = Flask(__name__)

    cfg = RateLimitConfig(
        max_requests=10,
        window_ms=60_000,
        on_limit_exceeded=my_429_handler,
    )
    app.wsgi_app = RateLimitMiddleware(app.wsgi_app, cfg)

    return app


# ---------------------------------------------------------------------------
# 7. Skip rate-limiting for health checks and internal IPs
# ---------------------------------------------------------------------------

def example_skip_routes():
    from flask import Flask, jsonify
    from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

    INTERNAL_PREFIXES = ("10.", "192.168.", "127.")
    SKIP_PATHS = {"/health", "/metrics", "/ping"}

    def skip_func(environ):
        path = environ.get("PATH_INFO", "")
        ip = environ.get("REMOTE_ADDR", "")
        return path in SKIP_PATHS or any(ip.startswith(p) for p in INTERNAL_PREFIXES)

    app = Flask(__name__)

    cfg = RateLimitConfig(
        max_requests=100,
        window_ms=60_000,
        skip_func=skip_func,
    )
    app.wsgi_app = RateLimitMiddleware(app.wsgi_app, cfg)

    @app.route("/health")
    def health():
        return jsonify({"status": "healthy"})     # never rate-limited

    @app.route("/api/data")
    def data():
        return jsonify({"data": [1, 2, 3]})       # rate-limited

    return app


# ---------------------------------------------------------------------------
# Quick smoke test (no external dependencies required)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from io import BytesIO
    from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

    cfg = RateLimitConfig(max_requests=3, window_ms=5_000)

    def dummy_app(environ, start_response):
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [b"OK"]

    mw = RateLimitMiddleware(dummy_app, cfg)

    def call(ip="1.2.3.4"):
        env = {
            "REQUEST_METHOD": "GET", "PATH_INFO": "/",
            "REMOTE_ADDR": ip,
            "wsgi.input": BytesIO(b""), "wsgi.errors": BytesIO(),
            "SERVER_NAME": "localhost", "SERVER_PORT": "8000",
        }
        captured = {}
        def sr(status, headers, exc=None):
            captured["status"] = status
            captured["headers"] = dict(headers)
        list(mw(env, sr))
        return captured

    print("Smoke test – max 3 requests per 5 s\n")
    for i in range(5):
        r = call()
        h = r["headers"]
        print(
            f"  Request {i+1}: {r['status']}  "
            f"Remaining={h.get('X-RateLimit-Remaining','–')}  "
            f"Reset={h.get('X-RateLimit-Reset','–')}"
        )