# URL Shortener API — Documentation

A lightweight URL shortening service built with **FastAPI**.  
All responses are JSON. All timestamps are **UTC ISO-8601**.

---

## Base URL

```
http://localhost:8000
```

Interactive Swagger UI: `http://localhost:8000/docs`  
ReDoc: `http://localhost:8000/redoc`

---

## Endpoints

---

### `POST /shorten` — Create a short URL

**Request body** (`application/json`)

| Field              | Type    | Required | Description                                              |
|--------------------|---------|----------|----------------------------------------------------------|
| `url`              | string  | ✅       | The long URL to shorten. Must include `http://` or `https://`. |
| `custom_alias`     | string  | ❌       | Custom short code (3–30 chars: letters, digits, `-`, `_`). |
| `expires_in_hours` | integer | ❌       | Hours until the link expires. Omit for a permanent link. |

**Responses**

| Status | Meaning                                           |
|--------|---------------------------------------------------|
| `201`  | Short URL created (or existing code returned for duplicate URL). |
| `409`  | Custom alias is already taken by a *different* URL. |
| `422`  | Validation error (invalid URL, alias too short, bad chars, etc.). |

**Response body**

```jsonc
{
  "short_code":    "aB3xYz",           // 6-char alphanumeric code
  "short_url":     "http://localhost:8000/aB3xYz",
  "original_url":  "https://very-long-url.example.com/page",
  "created_at":    "2026-05-29T10:00:00",
  "expires_at":    "2026-05-30T10:00:00",   // null if no expiry
  "is_new":        true                      // false when duplicate URL returned
}
```

---

### `GET /:code` — Redirect to original URL

Redirects the caller to the original URL (`302 Found`).  
Increments the **click counter** on every successful hit.

**Responses**

| Status | Meaning                     |
|--------|-----------------------------|
| `302`  | Redirect to original URL.   |
| `404`  | Code not found.             |
| `410`  | Link has expired.           |

---

### `GET /info/:code` — Get URL info & click stats

Returns metadata for a short code without redirecting.

**Responses**

| Status | Meaning         |
|--------|-----------------|
| `200`  | Metadata found. |
| `404`  | Code not found. |

**Response body**

```jsonc
{
  "short_code":    "aB3xYz",
  "short_url":     "http://localhost:8000/aB3xYz",
  "original_url":  "https://very-long-url.example.com/page",
  "created_at":    "2026-05-29T10:00:00",
  "expires_at":    "2026-05-30T10:00:00",   // null if no expiry
  "clicks":        42,
  "is_expired":    false
}
```

---

## Features Summary

| Feature               | Details                                                        |
|-----------------------|----------------------------------------------------------------|
| **Short codes**       | 6-character alphanumeric, randomly generated                   |
| **Duplicate handling**| Same URL always returns the same code (no duplicates stored)   |
| **Custom aliases**    | User-chosen codes, 3–30 chars, letters/digits/`-`/`_`         |
| **Expiration**        | Optional TTL in hours; expired links return `410 Gone`         |
| **Click tracking**    | Per-link counter incremented on every successful redirect      |
| **Storage**           | In-memory (production: swap `url_store` / `url_to_code` for Redis / DB) |

---

## Error Response Format

All errors follow FastAPI's standard format:

```json
{
  "detail": "Human-readable error message"
}
```

Validation errors (422) include a `detail` array with per-field information.

---

## Running the Service

```bash
# Install dependencies
pip install fastapi uvicorn

# Start server (auto-reload for development)
uvicorn main:app --reload --port 8000

# Run tests
pytest test_main.py -v
```