"""
tests/test_config_manager.py
Full test suite covering ConfigManager core and FastAPI endpoints.
"""

import json
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Make sure src/ is importable when running from project root
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from config_manager import ConfigManager
from main import app, _config

client = TestClient(app)

# ===========================================================================
# Fixtures
# ===========================================================================

SAMPLE_CONFIG = {
    "database": {
        "host": "localhost",
        "port": 5432,
        "name": "myapp",
    },
    "server": {
        "debug": True,
        "workers": 4,
    },
    "feature_flags": ["flag_a", "flag_b"],
}

ENV_CONFIG = {
    "database": {
        "host": "${TEST_DB_HOST}",
        "port": "${TEST_DB_PORT}",
        "name": "myapp_${NODE_ENV}",
    },
    "cache": {
        "url": "${CACHE_URL:-redis://localhost:6379}",
    },
}

DB_SCHEMA = {
    "type": "object",
    "required": ["database"],
    "properties": {
        "database": {
            "type": "object",
            "required": ["host", "port", "name"],
            "properties": {
                "host": {"type": "string"},
                "port": {"type": "integer"},
                "name": {"type": "string"},
            },
        }
    },
}


@pytest.fixture
def cfg() -> ConfigManager:
    """Fresh ConfigManager loaded with SAMPLE_CONFIG."""
    c = ConfigManager()
    c.loads(json.dumps(SAMPLE_CONFIG))
    return c


@pytest.fixture
def cfg_env(monkeypatch) -> ConfigManager:
    """ConfigManager with env-var template config and env vars set."""
    monkeypatch.setenv("TEST_DB_HOST", "db.example.com")
    monkeypatch.setenv("TEST_DB_PORT", "5432")
    monkeypatch.setenv("NODE_ENV", "production")
    c = ConfigManager()
    c.loads(json.dumps(ENV_CONFIG))
    return c


@pytest.fixture(autouse=True)
def reset_api_config():
    """Reset the singleton config between API tests."""
    _config.loads(json.dumps(SAMPLE_CONFIG))
    yield
    _config.loads(json.dumps(SAMPLE_CONFIG))


# ===========================================================================
# 1. ConfigManager Core — get / set / delete
# ===========================================================================

class TestGetValues:
    def test_top_level_key(self, cfg):
        assert isinstance(cfg.get("database"), dict)

    def test_nested_key(self, cfg):
        assert cfg.get("database.host") == "localhost"

    def test_nested_integer(self, cfg):
        assert cfg.get("database.port") == 5432

    def test_boolean_value(self, cfg):
        assert cfg.get("server.debug") is True

    def test_list_value(self, cfg):
        assert cfg.get("feature_flags") == ["flag_a", "flag_b"]

    def test_missing_key_returns_none(self, cfg):
        assert cfg.get("does.not.exist") is None

    def test_missing_key_returns_default(self, cfg):
        assert cfg.get("does.not.exist", 99) == 99

    def test_empty_config_returns_default(self):
        c = ConfigManager()
        assert c.get("any.key", "fallback") == "fallback"


class TestSetValues:
    def test_set_existing_key(self, cfg):
        cfg.set("database.port", 3306)
        assert cfg.get("database.port") == 3306

    def test_set_new_nested_key(self, cfg):
        cfg.set("database.ssl", True)
        assert cfg.get("database.ssl") is True

    def test_set_creates_intermediate_dicts(self, cfg):
        cfg.set("new.deep.key", "hello")
        assert cfg.get("new.deep.key") == "hello"

    def test_set_top_level_key(self, cfg):
        cfg.set("app_name", "myapp")
        assert cfg.get("app_name") == "myapp"

    def test_set_updates_raw(self, cfg):
        cfg.set("database.host", "newhost")
        assert cfg.get_raw("database.host") == "newhost"


class TestDeleteValues:
    def test_delete_leaf_key(self, cfg):
        cfg.delete("database.host")
        assert cfg.get("database.host") is None

    def test_delete_missing_key_raises(self, cfg):
        with pytest.raises(KeyError):
            cfg.delete("does.not.exist")

    def test_delete_nested_section(self, cfg):
        cfg.delete("server")
        assert cfg.get("server") is None


# ===========================================================================
# 2. Environment Variable Interpolation
# ===========================================================================

class TestEnvInterpolation:
    def test_simple_substitution(self, cfg_env):
        assert cfg_env.get("database.host") == "db.example.com"

    def test_numeric_string_substitution(self, cfg_env):
        assert cfg_env.get("database.port") == "5432"

    def test_concatenated_substitution(self, cfg_env):
        assert cfg_env.get("database.name") == "myapp_production"

    def test_default_value_used_when_env_missing(self, cfg_env):
        assert cfg_env.get("cache.url") == "redis://localhost:6379"

    def test_default_value_overridden_by_env(self, monkeypatch):
        monkeypatch.setenv("CACHE_URL", "redis://prod:6380")
        monkeypatch.setenv("TEST_DB_HOST", "h")
        monkeypatch.setenv("TEST_DB_PORT", "1")
        monkeypatch.setenv("NODE_ENV", "test")
        c = ConfigManager()
        c.loads(json.dumps(ENV_CONFIG))
        assert c.get("cache.url") == "redis://prod:6380"

    def test_missing_env_var_raises(self):
        c = ConfigManager()
        with pytest.raises(KeyError):
            c.loads('{"key": "${DEFINITELY_NOT_SET_XYZ}"}')

    def test_raw_preserves_template(self, cfg_env):
        assert cfg_env.get_raw("database.host") == "${TEST_DB_HOST}"

    def test_reload_env_picks_up_changes(self, monkeypatch):
        monkeypatch.setenv("TEST_DB_HOST", "first")
        monkeypatch.setenv("TEST_DB_PORT", "1")
        monkeypatch.setenv("NODE_ENV", "x")
        c = ConfigManager()
        c.loads(json.dumps(ENV_CONFIG))
        assert c.get("database.host") == "first"

        monkeypatch.setenv("TEST_DB_HOST", "second")
        c.reload_env()
        assert c.get("database.host") == "second"


# ===========================================================================
# 3. Schema Validation
# ===========================================================================

class TestSchemaValidation:
    def test_valid_config_returns_empty_errors(self, cfg):
        errors = cfg.validate(DB_SCHEMA)
        assert errors == []

    def test_missing_required_field(self, cfg):
        cfg.delete("database.host")
        errors = cfg.validate(DB_SCHEMA)
        assert any("host" in e for e in errors)

    def test_wrong_type_returns_error(self, cfg):
        cfg.set("database.port", "not-an-int")
        errors = cfg.validate(DB_SCHEMA)
        assert any("port" in e for e in errors)

    def test_missing_top_level_required(self):
        c = ConfigManager()
        c.loads('{"other": 1}')
        errors = c.validate(DB_SCHEMA)
        assert any("database" in e for e in errors)

    def test_invalid_schema_raises_value_error(self, cfg):
        with pytest.raises(ValueError, match="Invalid JSON Schema"):
            cfg.validate({"type": "not-a-valid-type-xyz"})


# ===========================================================================
# 4. File Load / Save
# ===========================================================================

class TestFileOperations:
    def test_load_json_file(self, tmp_path):
        f = tmp_path / "config.json"
        f.write_text(json.dumps(SAMPLE_CONFIG))
        c = ConfigManager()
        c.load(str(f))
        assert c.get("database.host") == "localhost"

    def test_load_nonexistent_file_raises(self):
        c = ConfigManager()
        with pytest.raises(FileNotFoundError):
            c.load("/no/such/file.json")

    def test_load_non_json_extension_raises(self, tmp_path):
        f = tmp_path / "config.yaml"
        f.write_text("{}")
        c = ConfigManager()
        with pytest.raises(ValueError, match="Only JSON"):
            c.load(str(f))

    def test_save_and_reload(self, tmp_path):
        f = tmp_path / "out.json"
        c = ConfigManager()
        c.loads(json.dumps(SAMPLE_CONFIG))
        c.save(str(f))
        assert f.exists()

        c2 = ConfigManager()
        c2.load(str(f))
        assert c2.get("database.host") == "localhost"

    def test_save_without_path_raises(self):
        c = ConfigManager()
        c.loads(json.dumps(SAMPLE_CONFIG))
        with pytest.raises(ValueError, match="No file path"):
            c.save()


# ===========================================================================
# 5. FastAPI Endpoints
# ===========================================================================

class TestAPILoad:
    def test_load_valid_config(self):
        r = client.post("/config/load", json={"json_content": SAMPLE_CONFIG, "interpolate": False})
        assert r.status_code == 200
        assert "keys" in r.json()

    def test_load_returns_keys(self):
        r = client.post("/config/load", json={"json_content": SAMPLE_CONFIG, "interpolate": False})
        assert set(r.json()["keys"]) == {"database", "server", "feature_flags"}


class TestAPIGet:
    def test_get_all(self):
        r = client.get("/config")
        assert r.status_code == 200
        assert "database" in r.json()

    def test_get_nested_key(self):
        r = client.get("/config/database.host")
        assert r.status_code == 200
        assert r.json()["value"] == "localhost"

    def test_get_with_default(self):
        r = client.get("/config/missing.key?default=fallback")
        assert r.status_code == 200
        assert r.json()["value"] == "fallback"

    def test_get_missing_key_404(self):
        r = client.get("/config/totally.missing.key")
        assert r.status_code == 404

    def test_get_raw_endpoint(self):
        _config.loads(json.dumps(ENV_CONFIG), interpolate=False)
        r = client.get("/config/raw")
        assert "${" in json.dumps(r.json())


class TestAPISet:
    def test_set_existing_key(self):
        r = client.put("/config/database.port", json={"value": 3306})
        assert r.status_code == 200
        assert r.json()["value"] == 3306

    def test_set_creates_new_key(self):
        r = client.put("/config/brand.new.key", json={"value": "hello"})
        assert r.status_code == 200
        get_r = client.get("/config/brand.new.key")
        assert get_r.json()["value"] == "hello"

    def test_set_string_value(self):
        r = client.put("/config/database.host", json={"value": "newhost"})
        assert r.status_code == 200


class TestAPIDelete:
    def test_delete_existing_key(self):
        r = client.delete("/config/server.debug")
        assert r.status_code == 200
        get_r = client.get("/config/server.debug")
        assert get_r.status_code == 404

    def test_delete_missing_key_404(self):
        r = client.delete("/config/no.such.key")
        assert r.status_code == 404


class TestAPIValidate:
    def test_validate_valid_config(self):
        r = client.post("/config/validate", json={"schema": DB_SCHEMA})
        assert r.status_code == 200
        body = r.json()
        assert body["valid"] is True
        assert body["errors"] == []

    def test_validate_invalid_config(self):
        client.put("/config/database.port", json={"value": "wrong-type"})
        r = client.post("/config/validate", json={"schema": DB_SCHEMA})
        assert r.status_code == 200
        body = r.json()
        assert body["valid"] is False
        assert len(body["errors"]) > 0

    def test_validate_bad_schema_400(self):
        r = client.post("/config/validate", json={"schema": {"type": "invalid-xyz"}})
        assert r.status_code == 400


class TestAPIReloadEnv:
    def test_reload_env_endpoint(self):
        r = client.post("/config/reload-env")
        assert r.status_code == 200
        assert "re-applied" in r.json()["message"]


class TestAPIHealth:
    def test_root(self):
        r = client.get("/")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"