# rate_limit_middleware

A zero-dependency, production-ready rate limiting middleware for Python web applications. Works with **Flask**, **FastAPI**, **Starlette**, and any raw **WSGI** app. Tracks requests per IP address, enforces configurable windows, and returns standard rate-limit headers on every response.

---

## Features

- Configurable request limit and window duration
- Per-IP tracking with automatic window resets
- Memory-efficient store with TTL-based cleanup — stale IPs are evicted automatically
- Thread-safe for multi-threaded WSGI servers (Gunicorn, uWSGI)
- Standard rate-limit response headers on every request
- `Retry-After` header included on `429` responses
- Express-style `rate_limit()` factory (`windowMs` / `max`)
- Per-route decorator for Flask
- ASGI middleware for FastAPI / Starlette
- Fully customisable: key function, skip function, 429 handler

---

## Installation

No external dependencies. Copy `rate_limit_middleware.py` into your project.

```bash
# Optional: install pytest for running the test suite
pip install pytest
```

---

## Quick Start

```python
from flask import Flask, jsonify
from rate_limit_middleware import RateLimitMiddleware, rate_limit

app = Flask(__name__)

# 100 requests per IP per minute — Express-style one-liner
app.wsgi_app = RateLimitMiddleware(
    app.wsgi_app,
    rate_limit(windowMs=60_000, max=100)
)

@app.route("/api/data")
def data():
    return jsonify({"message": "Hello!"})
```

Every response will carry these headers:

```
X-RateLimit-Limit:     100
X-RateLimit-Remaining: 95
X-RateLimit-Reset:     1640000000
```

And once the limit is exceeded:

```
HTTP/1.1 429 Too Many Requests
X-RateLimit-Limit:     100
X-RateLimit-Remaining: 0
X-RateLimit-Reset:     1640000000
Retry-After:           42
```

---

## Configuration

### `RateLimitConfig`

| Parameter           | Type         | Default  | Description                                              |
|---------------------|--------------|----------|----------------------------------------------------------|
| `max_requests`      | `int`        | `100`    | Maximum requests allowed per window                     |
| `window_ms`         | `int`        | `60000`  | Window duration in milliseconds                          |
| `key_func`          | `callable`   | `None`   | Custom function to extract the rate-limit key from the request. Defaults to IP extraction from `REMOTE_ADDR` / proxy headers. |
| `skip_func`         | `callable`   | `None`   | `(environ) -> bool`. Return `True` to bypass rate limiting for a request (e.g. health checks, internal IPs). |
| `on_limit_exceeded` | `callable`   | `None`   | Custom WSGI handler called instead of the default `429` response. Receives `(environ, start_response, headers)`. |

### `rate_limit()` factory

An Express-style shorthand that accepts both snake_case and camelCase:

```python
from rate_limit_middleware import rate_limit

# snake_case
cfg = rate_limit(window_ms=60_000, max=100)

# camelCase alias (matches Express / JavaScript convention)
cfg = rate_limit(windowMs=60_000, max=100)
```

---

## Response Headers

| Header                | Present on   | Value                                                        |
|-----------------------|--------------|--------------------------------------------------------------|
| `X-RateLimit-Limit`   | All responses | The configured `max_requests` for this window              |
| `X-RateLimit-Remaining` | All responses | Requests remaining in the current window (floor: `0`)    |
| `X-RateLimit-Reset`   | All responses | Unix timestamp (seconds) when the current window resets    |
| `Retry-After`         | `429` only   | Seconds until the window resets and requests are allowed again |

---

## Usage Examples

### 1 · Flask — Global Middleware

Applies to every route in the application.

```python
from flask import Flask, jsonify
from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

app = Flask(__name__)

app.wsgi_app = RateLimitMiddleware(
    app.wsgi_app,
    RateLimitConfig(max_requests=100, window_ms=60_000)
)
```

---

### 2 · Flask — Per-Route Decorator

Apply different limits to different endpoints.

```python
from flask import Flask, jsonify
from rate_limit_middleware import flask_rate_limit

app = Flask(__name__)

@app.route("/api/public")
@flask_rate_limit(max_requests=100, window_ms=60_000)   # 100 req / min
def public():
    return jsonify({"tier": "public"})

@app.route("/api/premium")
@flask_rate_limit(max_requests=1000, window_ms=60_000)  # 1 000 req / min
def premium():
    return jsonify({"tier": "premium"})

@app.route("/api/strict")
@flask_rate_limit(max_requests=5, window_ms=10_000)     # 5 req / 10 s
def strict():
    return jsonify({"tier": "strict"})
```

---

### 3 · FastAPI / Starlette — ASGI Middleware

```python
from fastapi import FastAPI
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
```

---

### 4 · Raw WSGI Application

```python
from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

def my_api(environ, start_response):
    start_response("200 OK", [("Content-Type", "application/json")])
    return [b'{"status": "ok"}']

cfg = RateLimitConfig(max_requests=50, window_ms=30_000)
application = RateLimitMiddleware(my_api, cfg)
```

---

### 5 · Rate-Limit by API Key (Custom Key Function)

Track by `X-API-Key` header instead of IP address. Unknown callers fall back to their IP.

```python
from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

def key_by_api_key(environ):
    for header in ("HTTP_X_API_KEY", "HTTP_AUTHORIZATION"):
        val = environ.get(header)
        if val:
            return val[:32]                     # truncate for safety
    return environ.get("REMOTE_ADDR", "anonymous")

cfg = RateLimitConfig(
    max_requests=200,
    window_ms=60_000,
    key_func=key_by_api_key,
)
app.wsgi_app = RateLimitMiddleware(app.wsgi_app, cfg)
```

---

### 6 · Custom 429 Response Body

Return `application/problem+json` instead of the default JSON payload.

```python
import json
from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

def my_429_handler(environ, start_response, headers):
    body = json.dumps({
        "type":   "https://httpstatuses.io/429",
        "title":  "Too Many Requests",
        "detail": "You have exceeded your request quota. Please slow down.",
        "reset":  int(headers.get("X-RateLimit-Reset", 0)),
    }).encode()
    response_headers = list(headers.items()) + [
        ("Content-Type", "application/problem+json"),
        ("Content-Length", str(len(body))),
    ]
    start_response("429 Too Many Requests", response_headers)
    return [body]

cfg = RateLimitConfig(
    max_requests=10,
    window_ms=60_000,
    on_limit_exceeded=my_429_handler,
)
app.wsgi_app = RateLimitMiddleware(app.wsgi_app, cfg)
```

---

### 7 · Skip Routes and Internal IPs

Health checks and traffic from internal IPs are never counted against the limit.

```python
from rate_limit_middleware import RateLimitMiddleware, RateLimitConfig

INTERNAL_PREFIXES = ("10.", "192.168.", "127.")
SKIP_PATHS = {"/health", "/metrics", "/ping"}

def skip_func(environ):
    path = environ.get("PATH_INFO", "")
    ip   = environ.get("REMOTE_ADDR", "")
    return path in SKIP_PATHS or any(ip.startswith(p) for p in INTERNAL_PREFIXES)

cfg = RateLimitConfig(
    max_requests=100,
    window_ms=60_000,
    skip_func=skip_func,
)
app.wsgi_app = RateLimitMiddleware(app.wsgi_app, cfg)
```

---

## IP Extraction

By default the middleware reads the client IP in this priority order:

1. `X-Forwarded-For` header (first address in the list)
2. `X-Real-IP` header
3. `REMOTE_ADDR` environ key
4. Falls back to `"unknown"` if none is present

To override this, pass a `key_func` to `RateLimitConfig` (see Example 5 above).

---

## How Window Resets Work

The middleware uses a **fixed window** algorithm:

```
Window 1 [T=0 … T=60s]  → up to 100 requests allowed
Window 2 [T=60 … T=120s] → counter resets to 0, 100 requests allowed again
```

Each IP's window starts on its **first request**, not on a global clock tick. When `time.now() − window_start ≥ window_duration` the counter resets atomically on the next incoming request from that IP.

---

## Memory Management

`InMemoryStore` uses a lazy TTL cleanup strategy:

- Cleanup runs at most once every `max(2 × window_duration, 60 s)`
- An IP entry is removed when its `window_start` is older than `2 × window_duration`
- The cleanup is piggybacked onto normal request processing — no background thread is required

This means memory grows with the number of **active** unique IPs, not the total historic count.

---

## Project Structure

```
rate_limit_middleware.py   # Middleware, store, config, headers, ASGI support
test_rate_limit.py         # 31-test pytest suite
examples.py                # 7 runnable usage patterns
README.md                  # This file
```

---

## Running the Tests

```bash
pytest test_rate_limit.py -v
```

Expected output: **31 passed**.

### Test Coverage

| Test Class | Tests | What is covered |
|---|---|---|
| `TestWindowState` | 2 | Dataclass initialisation, `reset()` |
| `TestInMemoryStore` | 8 | Incrementing, window expiry, per-IP isolation, thread safety (10 threads × 50 requests), TTL cleanup |
| `TestBuildRateLimitHeaders` | 4 | All three required headers, `remaining` floor at `0`, `Retry-After` presence and absence |
| `TestDefaultKeyFunc` | 4 | `REMOTE_ADDR` fallback, `X-Forwarded-For` priority, `X-Real-IP` second priority, missing addr |
| `TestRateLimitMiddleware` | 13 | First request allowed, headers on `200`, decrementing `Remaining`, correct `Limit` value, `429` enforcement, `Retry-After` on block, IP isolation, window reset, `skip_func`, custom `key_func`, custom `on_limit_exceeded`, `rate_limit()` factory |
| `TestConcurrentLoad` | 1 | Exactly 100 allowed + 100 blocked across 10 concurrent threads with no race conditions |

---

## API Reference

### `RateLimitMiddleware(app, config)`

WSGI middleware class.

| Argument | Type | Description |
|---|---|---|
| `app` | WSGI callable | The downstream application to wrap |
| `config` | `RateLimitConfig` | Rate limit configuration. Defaults to 100 req / 60 s. |

**Property:** `middleware.store` → the underlying `InMemoryStore` instance (useful for inspecting `tracked_ips` in tests or monitoring).

---

### `ASGIRateLimitMiddleware(app, max_requests, window_ms)`

ASGI middleware class for FastAPI / Starlette.

| Argument | Type | Default | Description |
|---|---|---|---|
| `app` | ASGI callable | — | The downstream application |
| `max_requests` | `int` | `100` | Maximum requests per window |
| `window_ms` | `int` | `60000` | Window duration in milliseconds |

---

### `flask_rate_limit(max_requests, window_ms)`

Flask view decorator. Each decorated function gets its own independent `InMemoryStore`.

---

### `build_rate_limit_headers(limit, remaining, reset_timestamp, retry_after)`

Standalone header builder. Returns a `dict[str, str]` with `X-RateLimit-*` keys. `remaining` is automatically clamped to `0`.

---

### `InMemoryStore(window_seconds)`

Thread-safe request tracker.

| Method | Returns | Description |
|---|---|---|
| `increment(key)` | `(count, window_start, reset_at)` | Atomically increment and return current state |
| `get_or_create(key)` | `WindowState` | Get or initialise the state for a key |
| `tracked_ips` | `int` | Number of IPs currently in the store |