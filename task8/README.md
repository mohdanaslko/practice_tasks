# Config Manager API

A production-ready **FastAPI** service for managing application configuration stored in JSON files.

## Features

| Feature | Details |
|---|---|
| **Nested access** | Dot-notation: `database.host`, `server.workers` |
| **Env interpolation** | `${VAR}` and `${VAR:-default}` syntax |
| **Schema validation** | JSON Schema Draft-7 via `jsonschema` |
| **REST API** | Full CRUD over HTTP with OpenAPI docs |
| **Test suite** | 40+ pytest tests (unit + integration) |

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the API server
uvicorn main:app --reload

# 3. Open interactive docs
open http://127.0.0.1:8000/docs
```

---

## Environment Variable Interpolation

Placeholders in config values are replaced at load time from `os.environ`.

| Syntax | Behaviour |
|---|---|
| `${DB_HOST}` | Replaced by `$DB_HOST`; raises `KeyError` if unset |
| `${DB_HOST:-localhost}` | Uses `localhost` when `$DB_HOST` is not set |

### Example `config.json`

```json
{
  "database": {
    "host": "${DB_HOST:-localhost}",
    "port": "${DB_PORT:-5432}",
    "name": "myapp_${NODE_ENV:-development}"
  }
}
```

```bash
export DB_HOST=db.prod.example.com
export DB_PORT=5432
export NODE_ENV=production
```

After loading, `config.get("database.host")` → `"db.prod.example.com"`.

---

## REST API Reference

### Load config

```http
POST /config/load
Content-Type: application/json

{
  "json_content": { "database": { "host": "localhost", "port": 5432 } },
  "interpolate": true
}
```

### Get a single value

```http
GET /config/database.host
GET /config/database.port?default=5432
```

Response:
```json
{ "key": "database.host", "value": "localhost" }
```

### Set a value

```http
PUT /config/database.port
Content-Type: application/json

{ "value": 3306 }
```

### Delete a key

```http
DELETE /config/database.host
```

### Validate against a schema

```http
POST /config/validate
Content-Type: application/json

{
  "schema": {
    "type": "object",
    "required": ["database"],
    "properties": {
      "database": {
        "type": "object",
        "required": ["host", "port"],
        "properties": {
          "host": { "type": "string" },
          "port": { "type": "integer" }
        }
      }
    }
  }
}
```

Response (valid):
```json
{ "valid": true, "errors": [] }
```

Response (invalid):
```json
{
  "valid": false,
  "errors": ["database.port: 'wrong' is not of type 'integer'"]
}
```

### Re-apply env interpolation

```http
POST /config/reload-env
```

---

## Python SDK Usage

You can use `ConfigManager` directly without the HTTP server:

```python
from src.config_manager import ConfigManager

config = ConfigManager()
config.load("examples/config.json")

# Get values
config.get("database.host")          # "localhost"
config.get("database.port", 5432)    # 5432 (with default)

# Set values
config.set("database.port", 3306)

# Validate
with open("examples/schema.json") as f:
    schema = json.load(f)

errors = config.validate(schema)
if errors:
    print("Validation failed:", errors)

# Save mutations back to disk
config.save()                         # overwrite original
config.save("/tmp/config.new.json")  # or to a new path
```

---

## Running Tests

```bash
pytest tests/ -v
```

Expected output:
```
tests/test_config_manager.py::TestGetValues::test_top_level_key            PASSED
tests/test_config_manager.py::TestGetValues::test_nested_key               PASSED
...
tests/test_config_manager.py::TestAPIValidate::test_validate_valid_config  PASSED
================================ 40 passed in 0.83s ================================
```

---

## Project Layout

```
config-manager/
├── main.py                  # FastAPI application + all routes
├── requirements.txt
├── src/
│   └── config_manager.py    # Core ConfigManager class
├── tests/
│   └── test_config_manager.py  # Full test suite
├── examples/
│   ├── config.json          # Sample config with env placeholders
│   └── schema.json          # JSON Schema for validation
└── docs/
    └── README.md
```

---

## API Endpoints Summary

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Health check |
| `GET` | `/config` | Full interpolated config |
| `GET` | `/config/raw` | Full raw config (with `${VAR}` intact) |
| `GET` | `/config/{key}` | Get single value (supports `?default=`) |
| `PUT` | `/config/{key}` | Set a value |
| `DELETE` | `/config/{key}` | Delete a key |
| `POST` | `/config/load` | Load JSON object |
| `POST` | `/config/load-file` | Load from server file path |
| `POST` | `/config/validate` | Validate against JSON Schema |
| `POST` | `/config/save` | Persist to disk |
| `POST` | `/config/reload-env` | Re-run env interpolation |