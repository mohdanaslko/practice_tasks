"""
Test suite for rate_limit_middleware.py
Run with: pytest test_rate_limit.py -v
"""

import time
import threading
import pytest
from unittest.mock import MagicMock, patch
from io import BytesIO

from rate_limit_middleware import (
    RateLimitConfig,
    RateLimitMiddleware,
    InMemoryStore,
    WindowState,
    build_rate_limit_headers,
    default_key_func,
    rate_limit,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_environ(ip: str = "1.2.3.4", path: str = "/api/test") -> dict:
    return {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "REMOTE_ADDR": ip,
        "SERVER_NAME": "localhost",
        "SERVER_PORT": "8000",
        "wsgi.input": BytesIO(b""),
        "wsgi.errors": BytesIO(),
    }


def make_app(status: str = "200 OK", body: bytes = b"OK"):
    """Minimal WSGI app for testing."""
    def app(environ, start_response):
        start_response(status, [("Content-Type", "text/plain")])
        return [body]
    return app


def call_middleware(middleware, environ) -> tuple:
    """Call a WSGI middleware and collect status + headers."""
    captured = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(middleware(environ, start_response))
    return captured.get("status"), captured.get("headers", {}), body


# ---------------------------------------------------------------------------
# WindowState tests
# ---------------------------------------------------------------------------

class TestWindowState:
    def test_initial_state(self):
        ws = WindowState()
        assert ws.count == 0
        assert ws.window_start <= time.time()

    def test_reset(self):
        ws = WindowState(count=50, window_start=time.time() - 100)
        now = time.time()
        ws.reset(now)
        assert ws.count == 0
        assert ws.window_start == now


# ---------------------------------------------------------------------------
# InMemoryStore tests
# ---------------------------------------------------------------------------

class TestInMemoryStore:
    def test_first_request_returns_one(self):
        store = InMemoryStore(window_seconds=60)
        count, _, _ = store.increment("10.0.0.1")
        assert count == 1

    def test_increments_correctly(self):
        store = InMemoryStore(window_seconds=60)
        ip = "10.0.0.2"
        for expected in range(1, 6):
            count, _, _ = store.increment(ip)
            assert count == expected

    def test_window_reset_after_expiry(self):
        store = InMemoryStore(window_seconds=0.05)
        ip = "10.0.0.3"
        store.increment(ip)
        store.increment(ip)
        time.sleep(0.1)
        count, _, _ = store.increment(ip)
        assert count == 1, "Counter should reset after window expires"

    def test_reset_timestamp_is_future(self):
        store = InMemoryStore(window_seconds=60)
        _, _, reset_at = store.increment("10.0.0.4")
        assert reset_at > time.time()

    def test_different_ips_tracked_independently(self):
        store = InMemoryStore(window_seconds=60)
        for i in range(3):
            store.increment("192.168.1.1")
        count, _, _ = store.increment("192.168.1.2")
        assert count == 1

    def test_thread_safety(self):
        store = InMemoryStore(window_seconds=60)
        ip = "concurrent.ip"
        results = []
        errors = []

        def worker():
            try:
                for _ in range(50):
                    c, _, _ = store.increment(ip)
                    results.append(c)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Thread errors: {errors}"
        assert max(results) == 500, "Expected 10 threads × 50 requests = 500"

    def test_memory_cleanup_removes_expired_entries(self):
        store = InMemoryStore(window_seconds=0.05)
        store._cleanup_interval = 0.1
        for i in range(10):
            store.increment(f"192.168.2.{i}")
        time.sleep(0.2)
        # Trigger cleanup via a new request
        store.increment("trigger.cleanup")
        assert store.tracked_ips < 11, "Stale entries should be cleaned up"

    def test_get_or_create_idempotent(self):
        store = InMemoryStore(window_seconds=60)
        s1 = store.get_or_create("same.ip")
        s2 = store.get_or_create("same.ip")
        assert s1 is s2


# ---------------------------------------------------------------------------
# Header builder tests
# ---------------------------------------------------------------------------

class TestBuildRateLimitHeaders:
    def test_standard_headers_present(self):
        h = build_rate_limit_headers(100, 95, 1_640_000_000)
        assert h["X-RateLimit-Limit"] == "100"
        assert h["X-RateLimit-Remaining"] == "95"
        assert h["X-RateLimit-Reset"] == "1640000000"

    def test_remaining_never_negative(self):
        h = build_rate_limit_headers(100, -5, 1_640_000_000)
        assert h["X-RateLimit-Remaining"] == "0"

    def test_retry_after_included_when_provided(self):
        h = build_rate_limit_headers(100, 0, 1_640_000_000, retry_after=30.7)
        assert h["Retry-After"] == "30"

    def test_retry_after_absent_when_not_needed(self):
        h = build_rate_limit_headers(100, 50, 1_640_000_000)
        assert "Retry-After" not in h


# ---------------------------------------------------------------------------
# IP extraction tests
# ---------------------------------------------------------------------------

class TestDefaultKeyFunc:
    def test_remote_addr_fallback(self):
        env = {"REMOTE_ADDR": "5.6.7.8"}
        assert default_key_func(env) == "5.6.7.8"

    def test_x_forwarded_for_preferred(self):
        env = {"REMOTE_ADDR": "127.0.0.1", "HTTP_X_FORWARDED_FOR": "9.10.11.12, 127.0.0.1"}
        assert default_key_func(env) == "9.10.11.12"

    def test_x_real_ip_second_priority(self):
        env = {"REMOTE_ADDR": "127.0.0.1", "HTTP_X_REAL_IP": "13.14.15.16"}
        assert default_key_func(env) == "13.14.15.16"

    def test_missing_remote_addr_returns_unknown(self):
        assert default_key_func({}) == "unknown"


# ---------------------------------------------------------------------------
# RateLimitMiddleware (WSGI) integration tests
# ---------------------------------------------------------------------------

class TestRateLimitMiddleware:
    def _make(self, max_requests=5, window_ms=60_000, **kwargs):
        cfg = RateLimitConfig(max_requests=max_requests, window_ms=window_ms, **kwargs)
        return RateLimitMiddleware(make_app(), cfg)

    # -- happy path --------------------------------------------------------

    def test_first_request_allowed(self):
        mw = self._make(max_requests=5)
        status, headers, _ = call_middleware(mw, make_environ())
        assert status == "200 OK"

    def test_rate_limit_headers_on_200(self):
        mw = self._make(max_requests=10)
        _, headers, _ = call_middleware(mw, make_environ())
        assert "X-RateLimit-Limit" in headers
        assert "X-RateLimit-Remaining" in headers
        assert "X-RateLimit-Reset" in headers

    def test_remaining_decrements_each_request(self):
        mw = self._make(max_requests=10)
        env = make_environ(ip="dec.test")
        remainders = []
        for _ in range(5):
            _, headers, _ = call_middleware(mw, env)
            remainders.append(int(headers["X-RateLimit-Remaining"]))
        assert remainders == [9, 8, 7, 6, 5]

    def test_limit_header_equals_configured_max(self):
        mw = self._make(max_requests=42)
        _, headers, _ = call_middleware(mw, make_environ())
        assert headers["X-RateLimit-Limit"] == "42"

    # -- limit enforcement -------------------------------------------------

    def test_429_on_exceeding_limit(self):
        mw = self._make(max_requests=3)
        env = make_environ(ip="limit.test")
        for _ in range(3):
            call_middleware(mw, env)
        status, headers, body = call_middleware(mw, env)
        assert status == "429 Too Many Requests"
        assert b"Too Many Requests" in body

    def test_retry_after_header_on_429(self):
        mw = self._make(max_requests=2)
        env = make_environ(ip="retry.test")
        for _ in range(3):
            status, headers, _ = call_middleware(mw, env)
        assert "Retry-After" in headers

    def test_ips_do_not_share_counters(self):
        mw = self._make(max_requests=2)
        for _ in range(3):
            call_middleware(mw, make_environ(ip="1.1.1.1"))
        status, _, _ = call_middleware(mw, make_environ(ip="2.2.2.2"))
        assert status == "200 OK"

    # -- window reset ------------------------------------------------------

    def test_counter_resets_after_window(self):
        mw = self._make(max_requests=2, window_ms=50)
        env = make_environ(ip="reset.test")
        for _ in range(3):
            call_middleware(mw, env)
        time.sleep(0.1)
        status, _, _ = call_middleware(mw, env)
        assert status == "200 OK"

    # -- skip function -----------------------------------------------------

    def test_skip_func_bypasses_limiting(self):
        def skip_health(environ):
            return environ.get("PATH_INFO") == "/health"

        mw = self._make(max_requests=1, skip_func=skip_health)
        env = make_environ(ip="skip.test", path="/health")
        for _ in range(10):
            status, _, _ = call_middleware(mw, env)
            assert status == "200 OK"

    # -- custom key function -----------------------------------------------

    def test_custom_key_func(self):
        def by_user(environ):
            return environ.get("HTTP_X_USER_ID", "anon")

        mw = self._make(max_requests=2, key_func=by_user)
        env_a = {**make_environ(), "HTTP_X_USER_ID": "user_a"}
        env_b = {**make_environ(), "HTTP_X_USER_ID": "user_b"}

        for _ in range(3):
            call_middleware(mw, env_a)
        status, _, _ = call_middleware(mw, env_b)
        assert status == "200 OK"

    # -- custom rejection handler ------------------------------------------

    def test_custom_on_limit_exceeded(self):
        def custom_handler(environ, start_response, headers):
            body = b"BLOCKED"
            start_response("403 Forbidden", list(headers.items()))
            return [body]

        mw = self._make(max_requests=1, on_limit_exceeded=custom_handler)
        env = make_environ(ip="custom.handler")
        call_middleware(mw, env)
        status, _, body = call_middleware(mw, env)
        assert status == "403 Forbidden"
        assert body == b"BLOCKED"

    # -- rate_limit factory ------------------------------------------------

    def test_rate_limit_factory(self):
        cfg = rate_limit(windowMs=30_000, max=50)
        assert cfg.max_requests == 50
        assert cfg.window_ms == 30_000


# ---------------------------------------------------------------------------
# Concurrent load test
# ---------------------------------------------------------------------------

class TestConcurrentLoad:
    def test_no_race_condition_under_load(self):
        cfg = RateLimitConfig(max_requests=100, window_ms=60_000)
        mw = RateLimitMiddleware(make_app(), cfg)
        env = make_environ(ip="load.test")
        statuses = []
        lock = threading.Lock()

        def worker():
            for _ in range(20):
                status, _, _ = call_middleware(mw, make_environ(ip="load.test"))
                with lock:
                    statuses.append(status)

        threads = [threading.Thread(target=worker) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        ok = statuses.count("200 OK")
        blocked = statuses.count("429 Too Many Requests")
        assert ok == 100, f"Expected exactly 100 allowed, got {ok}"
        assert blocked == 100, f"Expected exactly 100 blocked, got {blocked}"