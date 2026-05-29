"""
In-Memory Cache Engine with TTL Support
Thread-safe implementation using RLock for concurrent access.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class CacheEntry:
    """Represents a single cache entry with metadata."""
    value: Any
    created_at: float
    expires_at: Optional[float]  # None = no expiry

    @property
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return time.monotonic() > self.expires_at

    @property
    def remaining_ttl(self) -> Optional[float]:
        """Returns remaining TTL in seconds, None if no expiry, 0 if expired."""
        if self.expires_at is None:
            return None
        remaining = self.expires_at - time.monotonic()
        return max(0.0, remaining)


@dataclass
class CacheStats:
    """Snapshot of cache statistics."""
    total_entries: int
    total_hits: int
    total_misses: int
    hit_rate: float
    total_sets: int
    total_deletes: int
    total_evictions: int  # expired entries that were lazily removed
    uptime_seconds: float


class TTLCache:
    """
    Thread-safe in-memory cache with TTL support.

    Features:
    - Per-key TTL (time-to-live) in seconds
    - Lazy expiration (expired entries removed on access)
    - Background cleanup thread to prevent unbounded memory growth
    - Full statistics tracking
    - Supports any Python data type as value
    """

    def __init__(self, cleanup_interval: float = 60.0):
        """
        Args:
            cleanup_interval: How often (seconds) the background sweeper runs
                              to purge expired keys. Default: 60s.
        """
        self._store: dict[str, CacheEntry] = {}
        self._lock = threading.RLock()

        # Statistics counters
        self._hits = 0
        self._misses = 0
        self._sets = 0
        self._deletes = 0
        self._evictions = 0
        self._started_at = time.monotonic()

        # Background cleanup
        self._cleanup_interval = cleanup_interval
        self._stop_event = threading.Event()
        self._cleanup_thread = threading.Thread(
            target=self._background_cleanup,
            daemon=True,
            name="TTLCache-Cleanup",
        )
        self._cleanup_thread.start()

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """
        Store a value under *key*.

        Args:
            key:   Cache key (string).
            value: Any Python object.
            ttl:   Time-to-live in seconds. None means the entry never expires.
        """
        if not isinstance(key, str):
            raise TypeError(f"Cache key must be str, got {type(key).__name__}")
        if ttl is not None and ttl <= 0:
            raise ValueError(f"TTL must be a positive number, got {ttl}")

        now = time.monotonic()
        expires_at = (now + ttl) if ttl is not None else None
        entry = CacheEntry(value=value, created_at=now, expires_at=expires_at)

        with self._lock:
            self._store[key] = entry
            self._sets += 1

    def get(self, key: str, default: Any = None) -> Any:
        """
        Retrieve a value by key.

        Returns *default* (None) when the key is absent or expired.
        """
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return default

            if entry.is_expired:
                # Lazy eviction
                del self._store[key]
                self._evictions += 1
                self._misses += 1
                return default

            self._hits += 1
            return entry.value

    def delete(self, key: str) -> bool:
        """
        Delete a key. Returns True if key existed, False otherwise.
        """
        with self._lock:
            if key in self._store:
                del self._store[key]
                self._deletes += 1
                return True
            return False

    # Alias matching the spec
    def del_(self, key: str) -> bool:
        return self.delete(key)

    def clear(self) -> int:
        """
        Remove all entries. Returns the number of entries removed.
        """
        with self._lock:
            count = len(self._store)
            self._store.clear()
            self._deletes += count
            return count

    def has(self, key: str) -> bool:
        """
        Check whether *key* exists and has not expired.
        """
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return False
            if entry.is_expired:
                del self._store[key]
                self._evictions += 1
                return False
            return True

    def ttl(self, key: str, new_ttl: float) -> bool:
        """
        Update (extend/shrink) the TTL of an existing key.

        Args:
            key:     The cache key.
            new_ttl: New TTL in seconds from *now*.

        Returns:
            True if the key was found and updated, False otherwise.
        """
        if new_ttl <= 0:
            raise ValueError(f"TTL must be positive, got {new_ttl}")

        with self._lock:
            entry = self._store.get(key)
            if entry is None or entry.is_expired:
                if entry is not None:
                    del self._store[key]
                    self._evictions += 1
                return False
            entry.expires_at = time.monotonic() + new_ttl
            return True

    def get_ttl(self, key: str) -> Optional[float]:
        """
        Returns remaining TTL in seconds for *key*.
        None  → key exists with no expiry.
        0     → key has expired (or does not exist).
        float → seconds remaining.
        """
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return 0.0
            if entry.is_expired:
                del self._store[key]
                self._evictions += 1
                return 0.0
            return entry.remaining_ttl

    def stats(self) -> CacheStats:
        """Return a snapshot of current cache statistics."""
        with self._lock:
            total_requests = self._hits + self._misses
            hit_rate = (self._hits / total_requests) if total_requests > 0 else 0.0

            # Count only non-expired entries
            now = time.monotonic()
            live_entries = sum(
                1 for e in self._store.values()
                if e.expires_at is None or e.expires_at > now
            )

            return CacheStats(
                total_entries=live_entries,
                total_hits=self._hits,
                total_misses=self._misses,
                hit_rate=round(hit_rate * 100, 2),
                total_sets=self._sets,
                total_deletes=self._deletes,
                total_evictions=self._evictions,
                uptime_seconds=round(time.monotonic() - self._started_at, 2),
            )

    def keys(self) -> list[str]:
        """Return all live (non-expired) keys."""
        with self._lock:
            now = time.monotonic()
            return [
                k for k, e in self._store.items()
                if e.expires_at is None or e.expires_at > now
            ]

    def size(self) -> int:
        """Return the number of live entries."""
        return len(self.keys())

    # ------------------------------------------------------------------ #
    #  Internal helpers                                                    #
    # ------------------------------------------------------------------ #

    def _background_cleanup(self) -> None:
        """Periodic sweeper that removes expired entries proactively."""
        while not self._stop_event.wait(self._cleanup_interval):
            self._sweep_expired()

    def _sweep_expired(self) -> int:
        """Remove all expired entries. Returns count removed."""
        with self._lock:
            expired_keys = [
                k for k, e in self._store.items() if e.is_expired
            ]
            for k in expired_keys:
                del self._store[k]
                self._evictions += 1
            return len(expired_keys)

    def shutdown(self) -> None:
        """Stop the background cleanup thread gracefully."""
        self._stop_event.set()
        self._cleanup_thread.join(timeout=5)

    # Context-manager support
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.shutdown()

    def __len__(self):
        return self.size()

    def __contains__(self, key: str):
        return self.has(key)

    def __repr__(self):
        s = self.stats()
        return (
            f"TTLCache(entries={s.total_entries}, "
            f"hits={s.total_hits}, misses={s.total_misses}, "
            f"hit_rate={s.hit_rate}%)"
        )


# Module-level singleton (convenient for simple use-cases)
cache = TTLCache()