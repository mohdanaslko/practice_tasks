"""
URL Shortening Service — FastAPI
Timestamps stored as Unix epoch floats (time.time()).
Human-readable strings formatted with time.strftime / time.gmtime.
"""

import random
import string
import time
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel, field_validator

# ─── In-memory store ──────────────────────────────────────────────────────────

# { code: { url, created_at, expires_at, clicks } }
# created_at / expires_at are Unix epoch floats; None = no expiry
url_store: dict[str, dict] = {}

# reverse map: original_url → code (for de-dup)
url_to_code: dict[str, str] = {}

# ─── App ──────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="URL Shortener",
    description="A fast URL shortening service built with FastAPI.",
    version="1.0.0",
)

# ─── Schemas ──────────────────────────────────────────────────────────────────

class ShortenRequest(BaseModel):
    url: str
    custom_alias: Optional[str] = None
    expires_in_hours: Optional[int] = 2   # None = never expires

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v

    @field_validator("custom_alias")
    @classmethod
    def validate_alias(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not (3 <= len(v) <= 30):
            raise ValueError("Alias must be 3–30 characters long")
        allowed = string.ascii_letters + string.digits + "-_"
        if not all(c in allowed for c in v):
            raise ValueError("Alias may only contain letters, digits, hyphens, and underscores")
        return v


class ShortenResponse(BaseModel):
    short_code: str
    short_url: str
    original_url: str
    created_at: str
    expires_at: Optional[str]
    is_new: bool


class InfoResponse(BaseModel):
    short_code: str
    short_url: str
    original_url: str
    created_at: str
    expires_at: Optional[str]
    clicks: int
    is_expired: bool

# ─── Helpers ──────────────────────────────────────────────────────────────────

ALPHABET = string.ascii_letters + string.digits   # 62 chars
_FMT = "%Y-%m-%dT%H:%M:%SZ"                       # ISO-8601 UTC, no microseconds


def _generate_code(length: int = 6) -> str:
    """Return a random 6-character alphanumeric code not already in the store."""
    for _ in range(10):
        code = "".join(random.choices(ALPHABET, k=length))
        if code not in url_store:
            return code
    raise RuntimeError("Failed to generate a unique code — store may be full")


def _base_url(request: Request) -> str:
    return str(request.base_url).rstrip("/")


def _is_expired(entry: dict) -> bool:
    """Return True iff the entry has a non-None expiry that is in the past."""
    exp = entry["expires_at"]
    if exp is None:
        return False
    return time.time() > exp          # both are epoch floats


def _fmt(epoch: Optional[float]) -> Optional[str]:
    """Format a Unix epoch float as a UTC ISO-8601 string, or return None."""
    if epoch is None:
        return None
    return time.strftime(_FMT, time.gmtime(epoch))

# ─── Routes ───────────────────────────────────────────────────────────────────

@app.post("/shorten", response_model=ShortenResponse, status_code=201,
          summary="Create a short URL")
async def shorten_url(payload: ShortenRequest, request: Request):
    """
    **POST /shorten**

    Create a shortened URL.

    - `url` *(required)*: The long URL to shorten (must include scheme).
    - `custom_alias` *(optional)*: Custom short code (3–30 chars: letters, digits, `-`, `_`).
    - `expires_in_hours` *(optional)*: Hours until the link expires. Omit for permanent links.

    Submitting the same URL twice returns the existing code (`is_new: false`).
    """
    now = time.time()
    expires_at = now + payload.expires_in_hours * 3600 if payload.expires_in_hours else None

    # ── Custom alias path ──────────────────────────────────────────────────
    if payload.custom_alias:
        code = payload.custom_alias
        if code in url_store:
            existing = url_store[code]
            if existing["url"] != payload.url:
                raise HTTPException(
                    status_code=409,
                    detail=f"Alias '{code}' is already taken by a different URL.",
                )
            # Same URL + same alias → idempotent return
            return ShortenResponse(
                short_code=code,
                short_url=f"{_base_url(request)}/{code}",
                original_url=existing["url"],
                created_at=_fmt(existing["created_at"]),
                expires_at=_fmt(existing["expires_at"]),
                is_new=False,
            )
        # Brand-new alias
        entry = {"url": payload.url, "created_at": now, "expires_at": expires_at, "clicks": 0}
        url_store[code] = entry
        url_to_code[payload.url] = code
        return ShortenResponse(
            short_code=code,
            short_url=f"{_base_url(request)}/{code}",
            original_url=payload.url,
            created_at=_fmt(now),
            expires_at=_fmt(expires_at),
            is_new=True,
        )

    # ── De-duplicate: same URL already stored and not expired? ────────────
    if payload.url in url_to_code:
        code = url_to_code[payload.url]
        existing = url_store[code]
        if not _is_expired(existing):
            return ShortenResponse(
                short_code=code,
                short_url=f"{_base_url(request)}/{code}",
                original_url=existing["url"],
                created_at=_fmt(existing["created_at"]),
                expires_at=_fmt(existing["expires_at"]),
                is_new=False,
            )

    # ── Generate a new code ───────────────────────────────────────────────
    code = _generate_code()
    entry = {"url": payload.url, "created_at": now, "expires_at": expires_at, "clicks": 0}
    url_store[code] = entry
    url_to_code[payload.url] = code

    return ShortenResponse(
        short_code=code,
        short_url=f"{_base_url(request)}/{code}",
        original_url=payload.url,
        created_at=_fmt(now),
        expires_at=_fmt(expires_at),
        is_new=True,
    )


@app.get("/info/{code}", response_model=InfoResponse,
         summary="Get URL info and click stats")
async def get_info(code: str, request: Request):
    """
    **GET /info/{code}**

    Returns metadata for a short code without redirecting:
    original URL, timestamps, click count, and expiry status.
    """
    if code not in url_store:
        raise HTTPException(status_code=404, detail=f"Short code '{code}' not found.")
    entry = url_store[code]
    return InfoResponse(
        short_code=code,
        short_url=f"{_base_url(request)}/{code}",
        original_url=entry["url"],
        created_at=_fmt(entry["created_at"]),
        expires_at=_fmt(entry["expires_at"]),
        clicks=entry["clicks"],
        is_expired=_is_expired(entry),
    )


@app.get("/{code}", summary="Redirect to original URL")
async def redirect(code: str):
    """
    **GET /{code}**

    Redirects to the original URL (302). Increments the click counter.
    Returns **410 Gone** if expired, **404** if unknown.
    """
    if code not in url_store:
        raise HTTPException(status_code=404, detail=f"Short code '{code}' not found.")
    entry = url_store[code]
    if _is_expired(entry):
        raise HTTPException(status_code=410, detail="This short link has expired.")
    entry["clicks"] += 1
    return RedirectResponse(url=entry["url"], status_code=302)


@app.get("/", include_in_schema=False)
async def root():
    return JSONResponse({"message": "URL Shortener API — visit /docs for the interactive docs."})