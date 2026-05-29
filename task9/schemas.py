"""
Pydantic models for the TTL Cache REST API.
"""

from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator


# ── Request models ──────────────────────────────────────────────────────────

class SetRequest(BaseModel):
    value: Any = Field(..., description="Value to cache (any JSON-serialisable type)")
    ttl: Optional[float] = Field(
        default=None,
        gt=0,
        description="Time-to-live in seconds. Omit for no expiry.",
        examples=[300],
    )

    model_config = {"json_schema_extra": {"example": {"value": "hello world", "ttl": 300}}}


class UpdateTTLRequest(BaseModel):
    ttl: float = Field(..., gt=0, description="New TTL in seconds from now")

    model_config = {"json_schema_extra": {"example": {"ttl": 600}}}


# ── Response models ─────────────────────────────────────────────────────────

class SetResponse(BaseModel):
    key: str
    ttl: Optional[float]
    message: str = "OK"


class GetResponse(BaseModel):
    key: str
    value: Any
    remaining_ttl: Optional[float] = Field(
        description="Seconds until expiry. None = no expiry."
    )
    hit: bool


class DeleteResponse(BaseModel):
    key: str
    deleted: bool
    message: str


class HasResponse(BaseModel):
    key: str
    exists: bool


class TTLResponse(BaseModel):
    key: str
    updated: bool
    remaining_ttl: Optional[float]
    message: str


class ClearResponse(BaseModel):
    cleared: int
    message: str


class StatsResponse(BaseModel):
    total_entries: int
    total_hits: int
    total_misses: int
    hit_rate: float = Field(description="Hit rate as a percentage (0–100)")
    total_sets: int
    total_deletes: int
    total_evictions: int
    uptime_seconds: float


class KeysResponse(BaseModel):
    keys: list[str]
    count: int


class ErrorResponse(BaseModel):
    detail: str