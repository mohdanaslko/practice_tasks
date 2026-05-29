"""
TTL Cache — FastAPI Application
================================
REST API for the in-memory TTL cache engine.

Endpoints
---------
POST   /cache/{key}          → set (create / overwrite)
GET    /cache/{key}          → get
DELETE /cache/{key}          → delete
HEAD   /cache/{key}          → has (existence check)
PATCH  /cache/{key}/ttl      → update TTL
DELETE /cache                → clear all
GET    /cache                → list keys
GET    /stats                → cache statistics
GET    /health               → health check
"""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from cache_engine import TTLCache
from schemas import (
    ClearResponse,
    DeleteResponse,
    ErrorResponse,
    GetResponse,
    HasResponse,
    KeysResponse,
    SetRequest,
    SetResponse,
    StatsResponse,
    TTLResponse,
    UpdateTTLRequest,
)

# ── Application lifespan (startup / shutdown) ────────────────────────────────

cache: TTLCache


@asynccontextmanager
async def lifespan(app: FastAPI):
    global cache
    cache = TTLCache(cleanup_interval=30.0)   # sweep every 30 s
    print("✅  TTLCache started (background sweeper active)")
    yield
    cache.shutdown()
    print("🛑  TTLCache stopped")


# ── FastAPI app ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="In-Memory TTL Cache API",
    description=(
        "A thread-safe in-memory cache with per-key TTL support, "
        "lazy expiration, background cleanup, and full statistics."
    ),
    version="1.0.0",
    lifespan=lifespan,
    responses={422: {"model": ErrorResponse}},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _require_key_exists(key: str) -> None:
    """Raise 404 if key is absent / expired."""
    if not cache.has(key):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Key '{key}' not found or has expired.",
        )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
def health_check():
    """Simple liveness probe."""
    return {"status": "ok", "cache_size": cache.size()}


# ---------- SET -------------------------------------------------------------

@app.post(
    "/cache/{key}",
    response_model=SetResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Cache"],
    summary="Set a cache entry",
)
def set_entry(key: str, body: SetRequest):
    """
    Store **value** under **key** with an optional TTL (seconds).

    - `ttl=300` → entry expires in 5 minutes  
    - omit `ttl` → entry never expires
    """
    cache.set(key, body.value, body.ttl)
    return SetResponse(
        key=key,
        ttl=body.ttl,
        message=f"Key '{key}' set successfully.",
    )


# ---------- GET -------------------------------------------------------------

@app.get(
    "/cache/{key}",
    response_model=GetResponse,
    tags=["Cache"],
    summary="Get a cache entry",
)
def get_entry(key: str):
    """
    Retrieve the value stored under **key**.

    Returns `hit: false` and `value: null` when the key is missing/expired
    instead of a 404 — useful for cache-aside patterns.
    """
    value = cache.get(key)
    hit = value is not None or cache.has(key)   # distinguish None-values
    remaining = cache.get_ttl(key) if hit else None

    # Re-fetch after has() to correctly handle stored None values
    raw = cache._store.get(key)
    actual_value = raw.value if raw and not raw.is_expired else None
    actual_hit = raw is not None and not raw.is_expired

    return GetResponse(
        key=key,
        value=actual_value,
        remaining_ttl=remaining,
        hit=actual_hit,
    )


# ---------- DELETE ----------------------------------------------------------

@app.delete(
    "/cache/{key}",
    response_model=DeleteResponse,
    tags=["Cache"],
    summary="Delete a cache entry",
)
def delete_entry(key: str):
    """Delete the entry at **key**. Returns `deleted: false` if it didn't exist."""
    deleted = cache.delete(key)
    return DeleteResponse(
        key=key,
        deleted=deleted,
        message=f"Key '{key}' deleted." if deleted else f"Key '{key}' not found.",
    )


# ---------- HAS (HEAD) ------------------------------------------------------

@app.head(
    "/cache/{key}",
    tags=["Cache"],
    summary="Check key existence (HEAD)",
)
def has_entry_head(key: str):
    """
    Returns **200** if the key exists and is not expired, **404** otherwise.
    Body-less — useful for lightweight existence checks.
    """
    if cache.has(key):
        return Response(status_code=status.HTTP_200_OK)
    return Response(status_code=status.HTTP_404_NOT_FOUND)


@app.get(
    "/cache/{key}/exists",
    response_model=HasResponse,
    tags=["Cache"],
    summary="Check key existence (GET)",
)
def has_entry(key: str):
    """Returns a JSON body with `exists: true/false`."""
    return HasResponse(key=key, exists=cache.has(key))


# ---------- UPDATE TTL ------------------------------------------------------

@app.patch(
    "/cache/{key}/ttl",
    response_model=TTLResponse,
    tags=["Cache"],
    summary="Update TTL of an existing entry",
)
def update_ttl(key: str, body: UpdateTTLRequest):
    """
    Set a **new TTL** (seconds from *now*) on an existing key.
    Returns 404 if the key is absent or has already expired.
    """
    _require_key_exists(key)
    updated = cache.ttl(key, body.ttl)
    remaining = cache.get_ttl(key)
    return TTLResponse(
        key=key,
        updated=updated,
        remaining_ttl=remaining,
        message=f"TTL for '{key}' updated to {body.ttl}s." if updated
                else f"Key '{key}' not found.",
    )


# ---------- CLEAR -----------------------------------------------------------

@app.delete(
    "/cache",
    response_model=ClearResponse,
    tags=["Cache"],
    summary="Clear all cache entries",
)
def clear_cache():
    """Remove every entry from the cache."""
    count = cache.clear()
    return ClearResponse(
        cleared=count,
        message=f"Cache cleared. {count} entr{'y' if count == 1 else 'ies'} removed.",
    )


# ---------- LIST KEYS -------------------------------------------------------

@app.get(
    "/cache",
    response_model=KeysResponse,
    tags=["Cache"],
    summary="List all live cache keys",
)
def list_keys():
    """Returns all keys that are currently alive (not expired)."""
    keys = cache.keys()
    return KeysResponse(keys=keys, count=len(keys))


# ---------- STATS -----------------------------------------------------------

@app.get(
    "/stats",
    response_model=StatsResponse,
    tags=["Statistics"],
    summary="Cache statistics",
)
def get_stats():
    """
    Returns a snapshot of cache statistics:

    | Field | Description |
    |---|---|
    | `total_entries` | Live (non-expired) keys |
    | `total_hits` | Successful GET lookups |
    | `total_misses` | Failed GET lookups (absent / expired) |
    | `hit_rate` | `hits / (hits + misses) × 100` |
    | `total_sets` | Number of SET operations |
    | `total_deletes` | Number of DELETE operations |
    | `total_evictions` | Lazily or proactively removed expired entries |
    | `uptime_seconds` | Seconds since cache was initialised |
    """
    s = cache.stats()
    return StatsResponse(
        total_entries=s.total_entries,
        total_hits=s.total_hits,
        total_misses=s.total_misses,
        hit_rate=s.hit_rate,
        total_sets=s.total_sets,
        total_deletes=s.total_deletes,
        total_evictions=s.total_evictions,
        uptime_seconds=s.uptime_seconds,
    )