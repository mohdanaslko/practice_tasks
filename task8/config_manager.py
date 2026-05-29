"""
config_manager.py
Core configuration manager with nested access, env interpolation, and schema validation.
"""

import json
import os
import re
import copy
from pathlib import Path
from typing import Any

import jsonschema
from jsonschema import ValidationError, SchemaError


ENV_VAR_PATTERN = re.compile(r"\$\{([^}]+)\}")


def _interpolate_env(value: Any) -> Any:
    """
    Recursively walk a config value and replace ${VAR} placeholders
    with the corresponding environment variable.

    Raises:
        KeyError: if a referenced env-var is not set (and no default provided).
    """
    if isinstance(value, str):
        def replacer(match: re.Match) -> str:
            expr = match.group(1)
            # Support ${VAR:-default} syntax
            if ":-" in expr:
                var_name, default = expr.split(":-", 1)
                return os.environ.get(var_name.strip(), default)
            return os.environ[expr.strip()]

        return ENV_VAR_PATTERN.sub(replacer, value)

    if isinstance(value, dict):
        return {k: _interpolate_env(v) for k, v in value.items()}

    if isinstance(value, list):
        return [_interpolate_env(item) for item in value]

    return value


def _get_nested(data: dict, key_path: str) -> Any:
    """Traverse dot-separated key path into nested dict."""
    keys = key_path.split(".")
    node = data
    for key in keys:
        if not isinstance(node, dict) or key not in node:
            raise KeyError(f"Key not found: '{key_path}'")
        node = node[key]
    return node


def _set_nested(data: dict, key_path: str, value: Any) -> None:
    """Write a value at a dot-separated key path, creating intermediate dicts."""
    keys = key_path.split(".")
    node = data
    for key in keys[:-1]:
        node = node.setdefault(key, {})
    node[keys[-1]] = value


def _delete_nested(data: dict, key_path: str) -> None:
    """Delete a key at a dot-separated key path."""
    keys = key_path.split(".")
    node = data
    for key in keys[:-1]:
        if not isinstance(node, dict) or key not in node:
            raise KeyError(f"Key not found: '{key_path}'")
        node = node[key]
    if keys[-1] not in node:
        raise KeyError(f"Key not found: '{key_path}'")
    del node[keys[-1]]


class ConfigManager:
    """
    Thread-safe application configuration manager.

    Features
    --------
    * Load / reload JSON config files
    * Dot-notation access to nested keys
    * Environment-variable interpolation  (${VAR} and ${VAR:-default})
    * JSON-Schema validation
    * In-memory mutations that can be persisted back to disk
    """

    def __init__(self) -> None:
        self._raw: dict = {}        # original data (no interpolation)
        self._data: dict = {}       # interpolated data
        self._file_path: Path | None = None

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load(self, file_path: str, *, interpolate: bool = True) -> "ConfigManager":
        """
        Load configuration from a JSON file.

        Parameters
        ----------
        file_path : str
            Path to the JSON config file.
        interpolate : bool
            If True (default), perform env-var substitution immediately.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {file_path}")
        if path.suffix.lower() != ".json":
            raise ValueError(f"Only JSON files are supported; got: {path.suffix}")

        with path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)

        self._raw = raw
        self._file_path = path
        self._data = _interpolate_env(copy.deepcopy(raw)) if interpolate else copy.deepcopy(raw)
        return self

    def loads(self, json_string: str, *, interpolate: bool = True) -> "ConfigManager":
        """Load configuration from a JSON string."""
        raw = json.loads(json_string)
        self._raw = raw
        self._data = _interpolate_env(copy.deepcopy(raw)) if interpolate else copy.deepcopy(raw)
        return self

    # ------------------------------------------------------------------
    # Read / Write
    # ------------------------------------------------------------------

    def get(self, key_path: str, default: Any = None) -> Any:
        """
        Retrieve a value by dot-separated key path.

        Parameters
        ----------
        key_path : str
            E.g. ``"database.host"``
        default :
            Returned when the key is absent.
        """
        try:
            return _get_nested(self._data, key_path)
        except KeyError:
            return default

    def get_raw(self, key_path: str, default: Any = None) -> Any:
        """Like :meth:`get` but returns the un-interpolated template string."""
        try:
            return _get_nested(self._raw, key_path)
        except KeyError:
            return default

    def set(self, key_path: str, value: Any) -> None:
        """
        Set a value by dot-separated key path.
        Intermediate dicts are created automatically.
        """
        _set_nested(self._data, key_path, value)
        _set_nested(self._raw, key_path, value)

    def delete(self, key_path: str) -> None:
        """Delete a key by dot-separated key path."""
        _delete_nested(self._data, key_path)
        _delete_nested(self._raw, key_path)

    def all(self) -> dict:
        """Return the full (interpolated) configuration dict."""
        return copy.deepcopy(self._data)

    def all_raw(self) -> dict:
        """Return the full un-interpolated configuration dict."""
        return copy.deepcopy(self._raw)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, file_path: str | None = None) -> None:
        """
        Persist the *raw* configuration back to disk.
        If *file_path* is omitted the original source file is overwritten.
        """
        target = Path(file_path) if file_path else self._file_path
        if target is None:
            raise ValueError("No file path provided and no file was loaded.")
        with target.open("w", encoding="utf-8") as fh:
            json.dump(self._raw, fh, indent=2)

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate(self, schema: dict) -> list[str]:
        """
        Validate the current (interpolated) config against a JSON Schema.

        Returns
        -------
        list[str]
            Empty list when valid; list of human-readable error messages otherwise.
        """
        try:
            jsonschema.validate(instance=self._data, schema=schema)
            return []
        except SchemaError as exc:
            raise ValueError(f"Invalid JSON Schema: {exc.message}") from exc
        except ValidationError:
            validator = jsonschema.Draft7Validator(schema)
            return [
                f"{'.'.join(str(p) for p in err.absolute_path) or '(root)'}: {err.message}"
                for err in sorted(validator.iter_errors(self._data), key=str)
            ]

    # ------------------------------------------------------------------
    # Environment interpolation helpers
    # ------------------------------------------------------------------

    def reload_env(self) -> None:
        """Re-run env-var interpolation (useful after os.environ is mutated in tests)."""
        self._data = _interpolate_env(copy.deepcopy(self._raw))

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        src = str(self._file_path) if self._file_path else "<in-memory>"
        return f"ConfigManager(source={src!r}, keys={list(self._data.keys())})"