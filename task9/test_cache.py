"""
Test Suite for TTL Cache — Engine + FastAPI
===========================================
Run with:  pytest test_cache.py -v
"""

import time
import threading
import pytest
from fastapi.testclient import TestClient

# ── Import application ────────────────────────────────────────────────────────
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from cache_engine import TTLCache, CacheEntry
from main import app


# ╔══════════════════════════════════════════════════════════╗
# ║              UNIT TESTS — TTLCache engine                ║
# ╚══════════════════════════════════════════════════════════╝

@pytest.fixture
def cache():
    """Fresh cache for each test; cleanup thread disabled (interval=9999)."""
    c = TTLCache(cleanup_interval=9999)
    yield c
    c.shutdown()


class TestSetAndGet:
    def test_set_and_get_string(self, cache):
        cache.set("k", "hello")
        assert cache.get("k") == "hello"

    def test_set_and_get_integer(self, cache):
        cache.set("num", 42)
        assert cache.get("num") == 42

    def test_set_and_get_float(self, cache):
        cache.set("pi", 3.14159)
        assert cache.get("pi") == pytest.approx(3.14159)

    def test_set_and_get_list(self, cache):
        cache.set("lst", [1, 2, 3])
        assert cache.get("lst") == [1, 2, 3]

    def test_set_and_get_dict(self, cache):
        cache.set("d", {"a": 1, "b": 2})
        assert cache.get("d") == {"a": 1, "b": 2}

    def test_set_and_get_none_value(self, cache):
        cache.set("nothing", None)
        # None stored deliberately — has() should still return True
        assert cache.has("nothing") is True

    def test_get_missing_key_returns_default(self, cache):
        assert cache.get("missing") is None
        assert cache.get("missing", "fallback") == "fallback"

    def test_overwrite_key(self, cache):
        cache.set("x", 1)
        cache.set("x", 2)
        assert cache.get("x") == 2

    def test_invalid_key_type_raises(self, cache):
        with pytest.raises(TypeError):
            cache.set(123, "value")  # type: ignore

    def test_zero_ttl_raises(self, cache):
        with pytest.raises(ValueError):
            cache.set("k", "v", ttl=0)

    def test_negative_ttl_raises(self, cache):
        with pytest.raises(ValueError):
            cache.set("k", "v", ttl=-5)


class TestTTLExpiry:
    def test_entry_alive_within_ttl(self, cache):
        cache.set("k", "v", ttl=2)
        assert cache.get("k") == "v"

    def test_entry_expires_after_ttl(self, cache):
        cache.set("k", "v", ttl=0.1)
        time.sleep(0.15)
        assert cache.get("k") is None

    def test_has_returns_false_after_expiry(self, cache):
        cache.set("k", "v", ttl=0.1)
        time.sleep(0.15)
        assert cache.has("k") is False

    def test_no_ttl_entry_never_expires(self, cache):
        cache.set("k", "persistent")
        time.sleep(0.05)
        assert cache.get("k") == "persistent"

    def test_expired_entry_removed_lazily_on_get(self, cache):
        cache.set("k", "v", ttl=0.1)
        time.sleep(0.15)
        cache.get("k")          # triggers lazy eviction
        assert "k" not in cache._store

    def test_expired_entry_removed_lazily_on_has(self, cache):
        cache.set("k", "v", ttl=0.1)
        time.sleep(0.15)
        cache.has("k")
        assert "k" not in cache._store


class TestDelete:
    def test_delete_existing_key(self, cache):
        cache.set("k", "v")
        assert cache.delete("k") is True
        assert cache.get("k") is None

    def test_delete_missing_key(self, cache):
        assert cache.delete("ghost") is False

    def test_del_alias(self, cache):
        cache.set("k", "v")
        assert cache.del_("k") is True


class TestClear:
    def test_clear_all(self, cache):
        cache.set("a", 1)
        cache.set("b", 2)
        count = cache.clear()
        assert count == 2
        assert cache.size() == 0

    def test_clear_empty_cache(self, cache):
        assert cache.clear() == 0


class TestHas:
    def test_has_existing_key(self, cache):
        cache.set("k", "v")
        assert cache.has("k") is True

    def test_has_missing_key(self, cache):
        assert cache.has("ghost") is False

    def test_in_operator(self, cache):
        cache.set("k", "v")
        assert "k" in cache
        assert "ghost" not in cache


class TestUpdateTTL:
    def test_extend_ttl(self, cache):
        cache.set("k", "v", ttl=0.2)
        cache.ttl("k", 5)               # extend to 5 s
        time.sleep(0.25)
        assert cache.get("k") == "v"   # should still be alive

    def test_shorten_ttl_causes_expiry(self, cache):
        cache.set("k", "v", ttl=5)
        cache.ttl("k", 0.1)            # shorten to 100 ms
        time.sleep(0.15)
        assert cache.get("k") is None

    def test_ttl_on_missing_key(self, cache):
        assert cache.ttl("ghost", 10) is False

    def test_ttl_zero_raises(self, cache):
        cache.set("k", "v")
        with pytest.raises(ValueError):
            cache.ttl("k", 0)

    def test_get_ttl_remaining(self, cache):
        cache.set("k", "v", ttl=10)
        remaining = cache.get_ttl("k")
        assert 9 < remaining <= 10

    def test_get_ttl_no_expiry(self, cache):
        cache.set("k", "v")
        assert cache.get_ttl("k") is None

    def test_get_ttl_expired(self, cache):
        cache.set("k", "v", ttl=0.1)
        time.sleep(0.15)
        assert cache.get_ttl("k") == 0.0


class TestStats:
    def test_initial_stats(self, cache):
        s = cache.stats()
        assert s.total_entries == 0
        assert s.total_hits == 0
        assert s.total_misses == 0
        assert s.hit_rate == 0.0

    def test_hit_recorded(self, cache):
        cache.set("k", "v")
        cache.get("k")
        assert cache.stats().total_hits == 1

    def test_miss_recorded(self, cache):
        cache.get("ghost")
        assert cache.stats().total_misses == 1

    def test_hit_rate_calculation(self, cache):
        cache.set("k", "v")
        cache.get("k")   # hit
        cache.get("k")   # hit
        cache.get("x")   # miss
        s = cache.stats()
        assert s.hit_rate == pytest.approx(66.67, abs=0.01)

    def test_eviction_counted_on_expired_get(self, cache):
        cache.set("k", "v", ttl=0.1)
        time.sleep(0.15)
        cache.get("k")
        assert cache.stats().total_evictions == 1

    def test_sets_counted(self, cache):
        cache.set("a", 1)
        cache.set("b", 2)
        assert cache.stats().total_sets == 2

    def test_deletes_counted(self, cache):
        cache.set("k", "v")
        cache.delete("k")
        assert cache.stats().total_deletes == 1


class TestKeys:
    def test_lists_live_keys_only(self, cache):
        cache.set("a", 1)
        cache.set("b", 2, ttl=0.1)
        time.sleep(0.15)
        assert "a" in cache.keys()
        assert "b" not in cache.keys()


class TestThreadSafety:
    def test_concurrent_writes(self, cache):
        errors = []

        def writer(n):
            try:
                for i in range(100):
                    cache.set(f"key_{n}_{i}", i, ttl=10)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=writer, args=(n,)) for n in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == [], f"Thread errors: {errors}"
        assert cache.size() == 1000

    def test_concurrent_reads_and_writes(self, cache):
        cache.set("shared", 0)
        errors = []

        def reader():
            try:
                for _ in range(200):
                    cache.get("shared")
            except Exception as e:
                errors.append(e)

        def writer():
            try:
                for i in range(200):
                    cache.set("shared", i)
            except Exception as e:
                errors.append(e)

        threads = (
            [threading.Thread(target=reader) for _ in range(5)]
            + [threading.Thread(target=writer) for _ in range(5)]
        )
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == [], f"Thread errors: {errors}"

    def test_background_sweep_removes_expired(self):
        # Use very short sweep interval
        c = TTLCache(cleanup_interval=0.1)
        c.set("expire_me", "v", ttl=0.1)
        time.sleep(0.5)   # wait for at least one sweep
        assert "expire_me" not in c._store
        c.shutdown()


# ╔══════════════════════════════════════════════════════════╗
# ║             INTEGRATION TESTS — FastAPI                  ║
# ╚══════════════════════════════════════════════════════════╝

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _clear_between_api_tests(client):
    """Reset cache state before each API test."""
    client.delete("/cache")
    yield


class TestHealthEndpoint:
    def test_health_ok(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


class TestSetEndpoint:
    def test_set_string(self, client):
        r = client.post("/cache/greeting", json={"value": "hello", "ttl": 60})
        assert r.status_code == 201
        assert r.json()["key"] == "greeting"

    def test_set_integer(self, client):
        r = client.post("/cache/count", json={"value": 42})
        assert r.status_code == 201

    def test_set_nested_dict(self, client):
        r = client.post("/cache/user", json={"value": {"name": "Alice", "age": 30}})
        assert r.status_code == 201

    def test_set_zero_ttl_rejected(self, client):
        r = client.post("/cache/k", json={"value": "v", "ttl": 0})
        assert r.status_code == 422

    def test_set_negative_ttl_rejected(self, client):
        r = client.post("/cache/k", json={"value": "v", "ttl": -1})
        assert r.status_code == 422


class TestGetEndpoint:
    def test_get_existing_key(self, client):
        client.post("/cache/city", json={"value": "Lucknow"})
        r = client.get("/cache/city")
        assert r.status_code == 200
        body = r.json()
        assert body["value"] == "Lucknow"
        assert body["hit"] is True

    def test_get_missing_key(self, client):
        r = client.get("/cache/ghost")
        assert r.status_code == 200
        assert r.json()["hit"] is False
        assert r.json()["value"] is None

    def test_get_returns_remaining_ttl(self, client):
        client.post("/cache/tmp", json={"value": "x", "ttl": 300})
        r = client.get("/cache/tmp")
        remaining = r.json()["remaining_ttl"]
        assert 299 < remaining <= 300


class TestDeleteEndpoint:
    def test_delete_existing(self, client):
        client.post("/cache/to_del", json={"value": "bye"})
        r = client.delete("/cache/to_del")
        assert r.status_code == 200
        assert r.json()["deleted"] is True

    def test_delete_missing(self, client):
        r = client.delete("/cache/ghost")
        assert r.json()["deleted"] is False


class TestHasEndpoint:
    def test_head_existing_key(self, client):
        client.post("/cache/present", json={"value": 1})
        r = client.head("/cache/present")
        assert r.status_code == 200

    def test_head_missing_key(self, client):
        r = client.head("/cache/absent")
        assert r.status_code == 404

    def test_get_exists_endpoint(self, client):
        client.post("/cache/e", json={"value": True})
        r = client.get("/cache/e/exists")
        assert r.json()["exists"] is True


class TestUpdateTTLEndpoint:
    def test_update_ttl(self, client):
        client.post("/cache/tok", json={"value": "v", "ttl": 5})
        r = client.patch("/cache/tok/ttl", json={"ttl": 600})
        assert r.status_code == 200
        assert r.json()["updated"] is True
        assert r.json()["remaining_ttl"] > 599

    def test_update_ttl_missing_key(self, client):
        r = client.patch("/cache/ghost/ttl", json={"ttl": 600})
        assert r.status_code == 404


class TestClearEndpoint:
    def test_clear(self, client):
        client.post("/cache/a", json={"value": 1})
        client.post("/cache/b", json={"value": 2})
        r = client.delete("/cache")
        assert r.status_code == 200
        assert r.json()["cleared"] == 2


class TestListKeysEndpoint:
    def test_list_keys(self, client):
        client.post("/cache/x", json={"value": 1})
        client.post("/cache/y", json={"value": 2})
        r = client.get("/cache")
        keys = r.json()["keys"]
        assert "x" in keys
        assert "y" in keys
        assert r.json()["count"] == 2


class TestStatsEndpoint:
    def test_stats_structure(self, client):
        r = client.get("/stats")
        assert r.status_code == 200
        body = r.json()
        required = {
            "total_entries", "total_hits", "total_misses",
            "hit_rate", "total_sets", "total_deletes",
            "total_evictions", "uptime_seconds",
        }
        assert required.issubset(body.keys())

    def test_stats_reflect_operations(self, client):
        client.post("/cache/s1", json={"value": "a"})
        client.get("/cache/s1")         # hit
        client.get("/cache/missing")    # miss
        r = client.get("/stats")
        body = r.json()
        assert body["total_sets"] >= 1
        assert body["total_hits"] >= 1
        assert body["total_misses"] >= 1
        assert 0 <= body["hit_rate"] <= 100