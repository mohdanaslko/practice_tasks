"""
Test suite for the URL Shortening Service
Run with:  pytest test_main.py -v
"""

import time
import pytest
from fastapi.testclient import TestClient
from main import app, url_store, url_to_code


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def clear_store():
    url_store.clear()
    url_to_code.clear()
    yield
    url_store.clear()
    url_to_code.clear()


@pytest.fixture
def client():
    return TestClient(app, follow_redirects=False)


# ─── POST /shorten ─────────────────────────────────────────────────────────────

class TestShorten:

    def test_basic_shorten(self, client):
        r = client.post("/shorten", json={"url": "https://example.com"})
        assert r.status_code == 201
        data = r.json()
        assert len(data["short_code"]) == 6
        assert data["original_url"] == "https://example.com"
        assert data["is_new"] is True
        assert data["expires_at"] is None

    def test_short_code_alphanumeric(self, client):
        r = client.post("/shorten", json={"url": "https://example.com"})
        code = r.json()["short_code"]
        assert code.isalnum()

    def test_duplicate_url_returns_same_code(self, client):
        r1 = client.post("/shorten", json={"url": "https://example.com"})
        r2 = client.post("/shorten", json={"url": "https://example.com"})
        assert r1.json()["short_code"] == r2.json()["short_code"]
        assert r2.json()["is_new"] is False

    def test_different_urls_get_different_codes(self, client):
        c1 = client.post("/shorten", json={"url": "https://alpha.com"}).json()["short_code"]
        c2 = client.post("/shorten", json={"url": "https://beta.com"}).json()["short_code"]
        assert c1 != c2

    def test_invalid_url_rejected(self, client):
        r = client.post("/shorten", json={"url": "not-a-url"})
        assert r.status_code == 422

    def test_missing_url_rejected(self, client):
        r = client.post("/shorten", json={})
        assert r.status_code == 422

    # ── Custom alias ──────────────────────────────────────────────────────

    def test_custom_alias(self, client):
        r = client.post("/shorten", json={"url": "https://example.com", "custom_alias": "mylink"})
        assert r.status_code == 201
        assert r.json()["short_code"] == "mylink"

    def test_custom_alias_duplicate_same_url(self, client):
        client.post("/shorten", json={"url": "https://example.com", "custom_alias": "mylink"})
        r = client.post("/shorten", json={"url": "https://example.com", "custom_alias": "mylink"})
        assert r.status_code == 201
        assert r.json()["is_new"] is False

    def test_custom_alias_conflict(self, client):
        client.post("/shorten", json={"url": "https://alpha.com", "custom_alias": "taken"})
        r = client.post("/shorten", json={"url": "https://beta.com", "custom_alias": "taken"})
        assert r.status_code == 409

    def test_custom_alias_too_short(self, client):
        r = client.post("/shorten", json={"url": "https://example.com", "custom_alias": "ab"})
        assert r.status_code == 422

    def test_custom_alias_invalid_chars(self, client):
        r = client.post("/shorten", json={"url": "https://example.com", "custom_alias": "bad alias!"})
        assert r.status_code == 422

    # ── Expiry ────────────────────────────────────────────────────────────

    def test_expiry_set(self, client):
        r = client.post("/shorten", json={"url": "https://example.com", "expires_in_hours": 24})
        assert r.json()["expires_at"] is not None

    def test_no_expiry_by_default(self, client):
        r = client.post("/shorten", json={"url": "https://example.com"})
        assert r.json()["expires_at"] is None


# ─── GET /:code  (redirect) ────────────────────────────────────────────────────

class TestRedirect:

    def test_redirect_works(self, client):
        code = client.post("/shorten", json={"url": "https://example.com"}).json()["short_code"]
        r = client.get(f"/{code}")
        assert r.status_code == 302
        assert r.headers["location"] == "https://example.com"

    def test_unknown_code_404(self, client):
        r = client.get("/xxxxxx")
        assert r.status_code == 404

    def test_click_tracking(self, client):
        code = client.post("/shorten", json={"url": "https://example.com"}).json()["short_code"]
        for _ in range(3):
            client.get(f"/{code}")
        info = client.get(f"/info/{code}").json()
        assert info["clicks"] == 3

    def test_expired_link_returns_410(self, client):
        code = client.post("/shorten", json={"url": "https://example.com"}).json()["short_code"]
        # Back-date the expiry using epoch float — no datetime needed
        url_store[code]["expires_at"] = time.time() - 3600
        r = client.get(f"/{code}")
        assert r.status_code == 410


# ─── GET /info/:code ───────────────────────────────────────────────────────────

class TestInfo:

    def test_info_returns_metadata(self, client):
        code = client.post("/shorten", json={"url": "https://example.com"}).json()["short_code"]
        r = client.get(f"/info/{code}")
        assert r.status_code == 200
        data = r.json()
        assert data["original_url"] == "https://example.com"
        assert data["clicks"] == 0
        assert data["is_expired"] is False
        assert "created_at" in data

    def test_info_unknown_code_404(self, client):
        r = client.get("/info/zzzzzz")
        assert r.status_code == 404

    def test_info_shows_expired(self, client):
        code = client.post("/shorten", json={"url": "https://example.com"}).json()["short_code"]
        url_store[code]["expires_at"] = time.time() - 3600
        data = client.get(f"/info/{code}").json()
        assert data["is_expired"] is True

    def test_info_reflects_clicks(self, client):
        code = client.post("/shorten", json={"url": "https://example.com"}).json()["short_code"]
        client.get(f"/{code}")
        client.get(f"/{code}")
        assert client.get(f"/info/{code}").json()["clicks"] == 2