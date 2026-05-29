# FlexValidator — Data Validation Library

A flexible FastAPI-based validation service. POST any object with a schema and
receive `{ valid, errors }` back.

---

## Quick Start

```bash
pip install fastapi uvicorn
uvicorn main:app --reload
# API now live at http://127.0.0.1:8000
# Interactive docs at http://127.0.0.1:8000/docs
```

---

## API

### `POST /validate`

**Request body**

```json
{
  "schema": { "<field>": { <rules> }, ... },
  "data":   { "<field>": <value>,   ... }
}
```

**Response**

```json
{ "valid": true | false, "errors": ["..."] }
```

---

## Schema Rules Reference

### Common rules (all types)

| Rule       | Type    | Description                              |
|------------|---------|------------------------------------------|
| `type`     | string  | One of `string`, `number`, `email`, `url`, `date` |
| `required` | boolean | If `true`, field must be present and non-empty |
| `messages` | object  | Custom error messages (see below)        |

---

### `string`

Validates string values with optional length constraints.

| Rule  | Type | Description                    |
|-------|------|--------------------------------|
| `min` | int  | Minimum character length       |
| `max` | int  | Maximum character length       |

**Example**

```json
"name": { "type": "string", "required": true, "min": 2, "max": 50 }
```

---

### `number`

Validates integer or float values.

| Rule  | Type  | Description   |
|-------|-------|---------------|
| `min` | float | Minimum value |
| `max` | float | Maximum value |

**Example**

```json
"age": { "type": "number", "required": true, "min": 18, "max": 120 }
```

---

### `email`

Validates that the value is a properly formatted email address.

```json
"email": { "type": "email", "required": true }
```

Valid formats: `user@example.com`, `user+tag@mail.co.uk`, `123@sub.domain.org`

---

### `url`

Validates that the value is a URL starting with `http://` or `https://`.
Supports domains, `localhost`, IPv4, ports, and paths.

```json
"website": { "type": "url", "required": false }
```

Valid: `https://example.com`, `http://localhost:8080/api`, `https://192.168.1.1`

---

### `date`

Validates ISO date format `YYYY-MM-DD` by default. Override with `format`.

| Rule     | Type   | Description                             |
|----------|--------|-----------------------------------------|
| `format` | string | Python `strptime` format (default `%Y-%m-%d`) |

```json
"dob":  { "type": "date", "required": true }
"appt": { "type": "date", "required": true, "format": "%d/%m/%Y" }
```

---

## Custom Error Messages

Pass a `messages` object inside any field rule to override the default error text.

**Supported message keys**

| Key        | Triggered when…                            |
|------------|--------------------------------------------|
| `required` | field is missing or empty                  |
| `type`     | value has the wrong JS/Python type         |
| `min`      | value is below the minimum                 |
| `max`      | value is above the maximum                 |
| `format`   | email / url / date format is invalid       |

**Example**

```json
"age": {
  "type": "number",
  "required": true,
  "min": 18,
  "messages": {
    "required": "Age is mandatory.",
    "min": "You must be at least 18 years old."
  }
}
```

---

## Full Example

```bash
curl -X POST http://127.0.0.1:8000/validate \
  -H "Content-Type: application/json" \
  -d '{
    "schema": {
      "name":    { "type": "string",  "required": true, "min": 2, "max": 50 },
      "email":   { "type": "email",   "required": true },
      "age":     { "type": "number",  "required": true, "min": 18, "max": 120 },
      "website": { "type": "url",     "required": false },
      "dob":     { "type": "date",    "required": false }
    },
    "data": {
      "name":    "Alice",
      "email":   "alice@example.com",
      "age":     30,
      "website": "https://alice.dev",
      "dob":     "1994-06-15"
    }
  }'
```

**Response**

```json
{ "valid": true, "errors": [] }
```

---

## Using the Core Library Directly (Python)

```python
from app.validator import validate

schema = {
    "name":  { "type": "string", "required": True, "min": 2, "max": 50 },
    "email": { "type": "email",  "required": True },
    "age":   { "type": "number", "required": True, "min": 18 },
}

result = validate({"name": "A", "email": "bad", "age": 15}, schema)
# {
#   "valid": False,
#   "errors": [
#     "'name' must be at least 2 character(s) long (got 1).",
#     "'email' must be a valid email address (got 'bad').",
#     "'age' must be >= 18 (got 15)."
#   ]
# }
```

---

## Running Tests

```bash
pytest tests/ -v
# 72 tests (12+ per type) — all should pass
```

---

## Project Structure

```
practice_taks/
├── task6/
│   ├── __init__.py
│   ├── main.py        # FastAPI app + endpoints
│   ├── models.py      # Pydantic request/response models
│   └── validator.py   # Core validation engine
│   └── test_validator.py   # 72 test cases
    └── README.md
```