# In-Memory TTL Cache — FastAPI

A production-grade, thread-safe in-memory cache with per-key TTL (time-to-live) support,
built in Python using FastAPI. Entries auto-expire, statistics are tracked in real time,
and the full API is accessible over HTTP.

---

## Table of Contents

1. [What We Built](#what-we-built)
2. [Project Structure](#project-structure)
3. [How It Works](#how-it-works)
4. [Setup & Installation](#setup--installation)
5. [Running the Server](#running-the-server)
6. [API Reference](#api-reference)
7. [Manual Testing Guide](#manual-testing-guide)
8. [Running the Test Suite](#running-the-test-suite)
9. [Statistics Explained](#statistics-explained)
10. [Design Decisions](#design-decisions)

---

## What We Built

### The Problem
Applications often repeat expensive operations — database queries, API calls, heavy
computations. A cache stores the result the first time and returns it instantly on
subsequent requests. But stale data is dangerous, so each entry needs a TTL: a
deadline after which it is automatically discarded.

### What This Project Delivers

| Component | File | Purpose |
|---|---|---|
| **Cache Engine** | `cache_engine.py` | Core in-memory store — pure Python, zero external deps |
| **REST API** | `main.py` | FastAPI layer exposing the cache over HTTP |
| **Schemas** | `schemas.py` | Pydantic models for request/response validation |
| **Test Suite** | `test_cache.py` | 63 tests covering unit + integration scenarios |

### Key Features

- **Per-key TTL** — each entry can have its own expiry (or none at all)
- **Auto-expiration** — two-tier: lazy eviction on access + background sweeper thread
- **Any value type** — strings, numbers, lists, dicts, nested objects, `None`
- **Thread-safe** — `threading.RLock` protects all read/write operations
- **Live statistics** — hits, misses, hit rate, evictions, uptime
- **Full HTTP API** — set, get, delete, has, update TTL, clear, list keys, stats
- **Interactive Swagger UI** — auto-generated docs at `/docs`

---

## Project Structure

```
ttl_cache/
│
├── cache_engine.py     # TTLCache class — the brain of the project
├── main.py             # FastAPI app — HTTP endpoints
├── schemas.py          # Pydantic request/response models
├── test_cache.py       # 63-test suite (unit + integration)
└── requirements.txt    # Python dependencies
```

---

## How It Works

### Entry Lifecycle

```
cache.set("key", value, ttl=300)
        │
        ▼
┌─────────────────────────────────┐
│  CacheEntry                     │
│  ─────────────────────────────  │
│  value      = <your data>       │
│  created_at = time.monotonic()  │
│  expires_at = now + 300s        │
└─────────────────────────────────┘
        │
        │  300 seconds pass…
        ▼
  cache.get("key")  →  None   (lazy eviction triggers)
  cache.has("key")  →  False
```

### Two-Tier Expiry Strategy

```
Tier 1 — Lazy Eviction (on every access)
  Any get() / has() / ttl() call checks is_expired first.
  Stale entry is deleted before returning the result.

Tier 2 — Background Sweeper (every 30 seconds)
  A daemon thread scans all keys and removes expired ones.
  Prevents unbounded memory growth from keys that are never accessed again.
```

### Thread Safety

Every read and write acquires a `threading.RLock`. The reentrant lock allows the
same thread to call nested cache operations without deadlocking.

```
Thread A: set("x", 1)  ──┐
Thread B: get("x")     ──┤──▶  RLock serialises access  ──▶  safe
Thread C: stats()      ──┘
```

---

## Setup & Installation

### Prerequisites

- Python 3.10 or newer
- `pip`

### Install Dependencies

```bash
# Clone or download the project, then:
cd ttl_cache

pip install -r requirements.txt
```

`requirements.txt` contents:
```
fastapi>=0.111.0
uvicorn[standard]>=0.29.0
pydantic>=2.7.0
pytest>=8.2.0
pytest-asyncio>=0.23.0
httpx>=0.27.0
```

---

## Running the Server

### Development (auto-reload on file save)

```bash
uvicorn main:app --reload
```

### Production-style

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
```

> **Note:** Use `--workers 1` because the cache lives in process memory.
> Multiple workers do NOT share state.

### Confirm it started

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "ok",
  "cache_size": 0
}
```

### Swagger UI (interactive browser docs)

Open in your browser: **http://localhost:8000/docs**

You can call every endpoint directly from the browser — no curl needed.

---

## API Reference

### Base URL
```
http://localhost:8000
```

### Endpoints Overview

| Method | Path | Action |
|--------|------|--------|
| `GET` | `/health` | Liveness check |
| `POST` | `/cache/{key}` | Set a value |
| `GET` | `/cache/{key}` | Get a value |
| `DELETE` | `/cache/{key}` | Delete a key |
| `HEAD` | `/cache/{key}` | Check existence (no body) |
| `GET` | `/cache/{key}/exists` | Check existence (JSON body) |
| `PATCH` | `/cache/{key}/ttl` | Update TTL |
| `GET` | `/cache` | List all live keys |
| `DELETE` | `/cache` | Clear all entries |
| `GET` | `/stats` | Cache statistics |

---

## Manual Testing Guide

This section walks you through every operation step by step.
Run these `curl` commands in your terminal while the server is running.

---

### Step 1 — Health Check

Confirm the server is alive.

```bash
curl http://localhost:8000/health
```

```json
{"status": "ok", "cache_size": 0}
```

---

### Step 2 — Set a Value with TTL

Store a username that expires in 5 minutes (300 seconds).

```bash
curl -X POST http://localhost:8000/cache/username \
  -H "Content-Type: application/json" \
  -d '{"value": "alice", "ttl": 300}'
```

```json
{
  "key": "username",
  "ttl": 300.0,
  "message": "Key 'username' set successfully."
}
```

---

### Step 3 — Set a Value WITHOUT TTL (never expires)

```bash
curl -X POST http://localhost:8000/cache/app_version \
  -H "Content-Type: application/json" \
  -d '{"value": "2.1.0"}'
```

```json
{
  "key": "app_version",
  "ttl": null,
  "message": "Key 'app_version' set successfully."
}
```

---

### Step 4 — Set a Complex Value (nested object)

```bash
curl -X POST http://localhost:8000/cache/user_profile \
  -H "Content-Type: application/json" \
  -d '{
    "value": {"name": "Alice", "role": "admin", "scores": [10, 20, 30]},
    "ttl": 600
  }'
```

---

### Step 5 — Get a Value

```bash
curl http://localhost:8000/cache/username
```

```json
{
  "key": "username",
  "value": "alice",
  "remaining_ttl": 297.43,
  "hit": true
}
```

> `remaining_ttl` counts down in real time. Check it again in a few seconds to see it decrease.

---

### Step 6 — Get a Missing Key

```bash
curl http://localhost:8000/cache/does_not_exist
```

```json
{
  "key": "does_not_exist",
  "value": null,
  "remaining_ttl": null,
  "hit": false
}
```

> Returns `200` with `hit: false` rather than a `404` — intentional, useful for cache-aside patterns.

---

### Step 7 — Check Key Existence

**Option A — HEAD request (no response body, fastest)**

```bash
curl -I http://localhost:8000/cache/username
# HTTP/1.1 200 OK  →  key exists

curl -I http://localhost:8000/cache/ghost
# HTTP/1.1 404 Not Found  →  key absent
```

**Option B — GET with JSON body**

```bash
curl http://localhost:8000/cache/username/exists
```

```json
{"key": "username", "exists": true}
```

---

### Step 8 — Update TTL (extend or shorten)

Extend `username` to expire in 10 minutes from now:

```bash
curl -X PATCH http://localhost:8000/cache/username/ttl \
  -H "Content-Type: application/json" \
  -d '{"ttl": 600}'
```

```json
{
  "key": "username",
  "updated": true,
  "remaining_ttl": 599.98,
  "message": "TTL for 'username' updated to 600s."
}
```

Try updating a key that does not exist:

```bash
curl -X PATCH http://localhost:8000/cache/ghost/ttl \
  -H "Content-Type: application/json" \
  -d '{"ttl": 600}'
```

```json
{"detail": "Key 'ghost' not found or has expired."}
```

---

### Step 9 — List All Live Keys

```bash
curl http://localhost:8000/cache
```

```json
{
  "keys": ["username", "app_version", "user_profile"],
  "count": 3
}
```

---

### Step 10 — Delete a Single Key

```bash
curl -X DELETE http://localhost:8000/cache/username
```

```json
{
  "key": "username",
  "deleted": true,
  "message": "Key 'username' deleted."
}
```

Deleting it again:

```bash
curl -X DELETE http://localhost:8000/cache/username
```

```json
{
  "key": "username",
  "deleted": false,
  "message": "Key 'username' not found."
}
```

---

### Step 11 — Observe Auto-Expiry (TTL in action)

This is the most important behaviour to verify manually.

```bash
# 1. Set a key that expires in 5 seconds
curl -X POST http://localhost:8000/cache/temp_token \
  -H "Content-Type: application/json" \
  -d '{"value": "abc123", "ttl": 5}'

# 2. Get it immediately — should be a hit
curl http://localhost:8000/cache/temp_token
# → "hit": true, "remaining_ttl": ~4.9

# 3. Wait 6 seconds
sleep 6

# 4. Try to get it again — should be a miss
curl http://localhost:8000/cache/temp_token
# → "hit": false, "value": null
```

---

### Step 12 — View Statistics

```bash
curl http://localhost:8000/stats
```

```json
{
  "total_entries": 2,
  "total_hits": 4,
  "total_misses": 2,
  "hit_rate": 66.67,
  "total_sets": 3,
  "total_deletes": 1,
  "total_evictions": 1,
  "uptime_seconds": 42.1
}
```

Run several GETs (hits and misses) and watch `hit_rate` change.

---

### Step 13 — Clear All Entries

```bash
curl -X DELETE http://localhost:8000/cache
```

```json
{
  "cleared": 2,
  "message": "Cache cleared. 2 entries removed."
}
```

---

### Step 14 — Validation Errors (expected failures)

**Zero TTL — should be rejected:**

```bash
curl -X POST http://localhost:8000/cache/k \
  -H "Content-Type: application/json" \
  -d '{"value": "v", "ttl": 0}'
# → 422 Unprocessable Entity
```

**Negative TTL — should be rejected:**

```bash
curl -X POST http://localhost:8000/cache/k \
  -H "Content-Type: application/json" \
  -d '{"value": "v", "ttl": -10}'
# → 422 Unprocessable Entity
```

---

### Quick End-to-End Script

Paste this entire block into your terminal to run a full smoke test:

```bash
BASE="http://localhost:8000"

echo "=== Health ==="
curl -s $BASE/health | python3 -m json.tool

echo -e "\n=== Set entries ==="
curl -s -X POST $BASE/cache/name -H "Content-Type: application/json" -d '{"value":"Alice","ttl":60}' | python3 -m json.tool
curl -s -X POST $BASE/cache/score -H "Content-Type: application/json" -d '{"value":99}' | python3 -m json.tool

echo -e "\n=== Get entries ==="
curl -s $BASE/cache/name | python3 -m json.tool
curl -s $BASE/cache/score | python3 -m json.tool
curl -s $BASE/cache/ghost | python3 -m json.tool

echo -e "\n=== List keys ==="
curl -s $BASE/cache | python3 -m json.tool

echo -e "\n=== Update TTL ==="
curl -s -X PATCH $BASE/cache/name/ttl -H "Content-Type: application/json" -d '{"ttl":600}' | python3 -m json.tool

echo -e "\n=== Stats ==="
curl -s $BASE/stats | python3 -m json.tool

echo -e "\n=== Delete name ==="
curl -s -X DELETE $BASE/cache/name | python3 -m json.tool

echo -e "\n=== Clear all ==="
curl -s -X DELETE $BASE/cache | python3 -m json.tool

echo -e "\n=== Final stats ==="
curl -s $BASE/stats | python3 -m json.tool
```

---

## Running the Test Suite

```bash
# Run all 63 tests with verbose output
pytest test_cache.py -v

# Run only the cache engine unit tests
pytest test_cache.py -v -k "not Endpoint"

# Run only the FastAPI integration tests
pytest test_cache.py -v -k "Endpoint"

# Run a specific test class
pytest test_cache.py::TestTTLExpiry -v
pytest test_cache.py::TestThreadSafety -v
pytest test_cache.py::TestStats -v

# Run with coverage (requires pytest-cov)
pip install pytest-cov
pytest test_cache.py --cov=. --cov-report=term-missing
```

### Test Coverage Breakdown

| Class | Tests | What Is Verified |
|---|---|---|
| `TestSetAndGet` | 11 | All data types, overwrite, invalid key/TTL |
| `TestTTLExpiry` | 6 | Expiry timing, lazy eviction, no-TTL entries |
| `TestDelete` | 3 | Delete existing/missing, `del_` alias |
| `TestClear` | 2 | Clear populated and empty cache |
| `TestHas` | 3 | `has()`, `in` operator |
| `TestUpdateTTL` | 7 | Extend, shorten, missing key, `get_ttl` |
| `TestStats` | 7 | Hits, misses, hit rate, evictions, sets, deletes |
| `TestKeys` | 1 | Live-only key listing |
| `TestThreadSafety` | 3 | 10 concurrent writers, mixed reads/writes, sweeper |
| `TestHealthEndpoint` | 1 | `/health` |
| `TestSetEndpoint` | 5 | Valid/invalid sets via HTTP |
| `TestGetEndpoint` | 3 | Hit, miss, remaining TTL in response |
| `TestDeleteEndpoint` | 2 | Delete existing/missing via HTTP |
| `TestHasEndpoint` | 3 | HEAD 200/404, GET exists |
| `TestUpdateTTLEndpoint` | 2 | Update TTL, missing key 404 |
| `TestClearEndpoint` | 1 | Clear via HTTP |
| `TestListKeysEndpoint` | 1 | Keys list via HTTP |
| `TestStatsEndpoint` | 2 | Response structure, values reflect ops |

---

## Statistics Explained

| Field | Description | Resets on |
|---|---|---|
| `total_entries` | Live (non-expired) keys right now | — (live count) |
| `total_hits` | `get()` calls that found a live key | Server restart |
| `total_misses` | `get()` calls that found nothing (absent or expired) | Server restart |
| `hit_rate` | `hits / (hits + misses) × 100` — higher is better | Server restart |
| `total_sets` | Number of `set()` calls | Server restart |
| `total_deletes` | Number of `delete()` / `clear()` calls | Server restart |
| `total_evictions` | Expired entries removed (lazily or by sweeper) | Server restart |
| `uptime_seconds` | Seconds since the cache was initialised | Server restart |

A healthy production cache should have a `hit_rate` above 80%.

---

## Design Decisions

### Why `time.monotonic()` instead of `time.time()`?
`time.time()` can jump backward (DST, NTP sync, manual clock change).
`time.monotonic()` always increases — TTL calculations are never corrupted by clock drift.

### Why lazy eviction AND a background sweeper?
Lazy eviction alone means a key written once and never read again stays in memory forever.
The background sweeper reclaims that memory even for "forgotten" keys.

### Why `threading.RLock` (reentrant) instead of plain `Lock`?
Some internal methods call other methods that also acquire the lock (e.g., `has()` inside
`ttl()`). A plain `Lock` would deadlock; `RLock` lets the same thread re-acquire safely.

### Why `workers 1` in production?
The cache lives in the process heap. Two uvicorn workers = two separate, unsynchronised
caches. For a shared cache across workers, swap the backend for Redis or Memcached —
the API contract stays identical.