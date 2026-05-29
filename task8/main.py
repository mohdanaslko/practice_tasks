"""
main.py  –  FastAPI REST API for the Configuration Manager
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from config_manager import ConfigManager

# ---------------------------------------------------------------------------
# App & singleton config instance
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Config Manager API",
    description=(
        "Manage application configuration from JSON files.\n\n"
        "Supports **nested dot-notation access**, "
        "**environment-variable interpolation** (`${VAR}` / `${VAR:-default}`), "
        "and **JSON Schema validation**."
    ),
    version="1.0.0",
)

_config = ConfigManager()


# ---------------------------------------------------------------------------
# Pydantic request / response models
# ---------------------------------------------------------------------------

class LoadRequest(BaseModel):
    json_content: dict = Field(..., description="Raw JSON config object to load")
    interpolate: bool = Field(True, description="Apply env-var interpolation on load")


class SetRequest(BaseModel):
    value: Any = Field(..., description="Value to store at the given key path")


class ValidateRequest(BaseModel):
    schema_: dict = Field(..., alias="schema", description="JSON Schema (Draft-7) to validate against")

    model_config = {"populate_by_name": True}


class SaveRequest(BaseModel):
    file_path: str | None = Field(None, description="Destination path; omit to overwrite the loaded file")


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", tags=["Health"])
def root():
    """Health-check / welcome endpoint."""
    return {"status": "ok", "service": "Config Manager API", "version": "1.0.0"}


# ── Load ──────────────────────────────────────────────────────────────────

@app.post(
    "/config/load",
    status_code=status.HTTP_200_OK,
    tags=["Config"],
    summary="Load a JSON config object",
)
def load_config(body: LoadRequest):
    """
    Load a configuration object directly (no disk I/O required for testing).
    Environment variables are interpolated unless `interpolate=false`.
    """
    try:
        _config.loads(json.dumps(body.json_content), interpolate=body.interpolate)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "Configuration loaded successfully", "keys": list(_config.all().keys())}


@app.post(
    "/config/load-file",
    status_code=status.HTTP_200_OK,
    tags=["Config"],
    summary="Load config from a file path on the server",
)
def load_config_file(file_path: str):
    """
    Load configuration from a JSON file that exists on the server filesystem.
    """
    try:
        _config.load(file_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "Configuration loaded successfully", "keys": list(_config.all().keys())}


# ── Get ───────────────────────────────────────────────────────────────────

@app.get(
    "/config",
    tags=["Config"],
    summary="Return the entire (interpolated) config",
)
def get_all_config():
    """Return the full configuration dictionary."""
    return _config.all()


@app.get(
    "/config/raw",
    tags=["Config"],
    summary="Return the raw (un-interpolated) config",
)
def get_all_raw():
    """Return config with `${VAR}` placeholders still intact."""
    return _config.all_raw()


@app.get(
    "/config/{key_path:path}",
    tags=["Config"],
    summary="Get a single value by dot-notation key path",
)
def get_config_value(key_path: str, default: str | None = None):
    """
    Retrieve a nested value.

    - `key_path` – dot-separated path, e.g. `database.host`
    - `default` – optional fallback (query param)
    """
    value = _config.get(key_path, default)
    if value is None and default is None:
        # Distinguish "key missing" from "key present with null value"
        if _config.get(key_path, "__sentinel__") == "__sentinel__":
            raise HTTPException(
                status_code=404,
                detail=f"Key '{key_path}' not found in configuration",
            )
    return {"key": key_path, "value": value}


# ── Set / Delete ──────────────────────────────────────────────────────────

@app.put(
    "/config/{key_path:path}",
    tags=["Config"],
    summary="Set a value at a dot-notation key path",
)
def set_config_value(key_path: str, body: SetRequest):
    """
    Create or overwrite a config value.
    Intermediate nested objects are created automatically.
    """
    try:
        _config.set(key_path, body.value)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": f"Key '{key_path}' set successfully", "key": key_path, "value": body.value}


@app.delete(
    "/config/{key_path:path}",
    tags=["Config"],
    summary="Delete a key from the config",
)
def delete_config_value(key_path: str):
    """Remove a key (and its subtree) from the configuration."""
    try:
        _config.delete(key_path)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Key '{key_path}' not found")
    return {"message": f"Key '{key_path}' deleted successfully"}


# ── Validate ──────────────────────────────────────────────────────────────

@app.post(
    "/config/validate",
    tags=["Config"],
    summary="Validate the current config against a JSON Schema",
)
def validate_config(body: ValidateRequest):
    """
    Validate the loaded configuration against a [JSON Schema (Draft-7)](https://json-schema.org/).

    Returns `valid: true` with an empty `errors` list on success,
    or `valid: false` with human-readable `errors` on failure.
    """
    try:
        errors = _config.validate(body.schema_)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }


# ── Persistence ───────────────────────────────────────────────────────────

@app.post(
    "/config/save",
    tags=["Config"],
    summary="Persist the current config to disk",
)
def save_config(body: SaveRequest | None = None):
    """Save the raw configuration back to disk."""
    file_path = body.file_path if body else None
    try:
        _config.save(file_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "Configuration saved", "file_path": file_path}


# ── Env reload ────────────────────────────────────────────────────────────

@app.post(
    "/config/reload-env",
    tags=["Config"],
    summary="Re-run environment-variable interpolation",
)
def reload_env():
    """
    Re-apply `${VAR}` substitution using the *current* process environment.
    Useful when env-vars change at runtime.
    """
    _config.reload_env()
    return {"message": "Environment variables re-applied"}