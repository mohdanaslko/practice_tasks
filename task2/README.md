# Todo List API

A lightweight REST API for managing todos, built with **FastAPI** and in-memory storage.

---

## Quick Start

### 1. Install dependencies

```bash
pip install fastapi uvicorn pytest httpx
```

### 2. Run the server

```bash
uvicorn main:app --reload
```

The API is now live at `http://localhost:8000`.
Interactive docs are available at `http://localhost:8000/docs`.

### 3. Run the tests

```bash
pytest test_main.py -v
```

---

## API Reference

### Data Model

| Field         | Type      | Description                          |
|---------------|-----------|--------------------------------------|
| `id`          | `string`  | UUID, auto-generated                 |
| `title`       | `string`  | Required, non-blank                  |
| `description` | `string`  | Optional, defaults to `""`           |
| `completed`   | `boolean` | Defaults to `false`                  |
| `createdAt`   | `string`  | ISO 8601 UTC timestamp, auto-set     |

---

### `GET /todos`

List all todos.

**Response `200`**
```json
[
  {
    "id": "a1b2c3d4-...",
    "title": "Learn FastAPI",
    "description": "Read the docs",
    "completed": false,
    "createdAt": "2024-01-15T10:00:00+00:00"
  }
]
```

---

### `GET /todos/:id`

Get a single todo by ID.

**Response `200`**
```json
{
  "id": "a1b2c3d4-...",
  "title": "Learn FastAPI",
  "description": "Read the docs",
  "completed": false,
  "createdAt": "2024-01-15T10:00:00+00:00"
}
```

**Response `404`** — todo not found
```json
{ "detail": "Todo 'a1b2c3d4-...' not found" }
```

---

### `POST /todos`

Create a new todo.

**Request body**
```json
{
  "title": "Learn FastAPI",
  "description": "Read the docs"
}
```

| Field         | Required | Notes          |
|---------------|----------|----------------|
| `title`       | ✅        | Non-blank      |
| `description` | ❌        | Defaults to `""` |

**Response `201`**
```json
{
  "id": "a1b2c3d4-...",
  "title": "Learn FastAPI",
  "description": "Read the docs",
  "completed": false,
  "createdAt": "2024-01-15T10:00:00+00:00"
}
```

**Response `422`** — validation error (e.g. missing or blank title)

---

### `PUT /todos/:id`

Partially update a todo. All fields are optional — only supplied fields are changed.

**Request body**
```json
{
  "title": "New title",
  "description": "New description",
  "completed": true
}
```

**Response `200`** — returns the updated todo

**Response `404`** — todo not found

---

### `DELETE /todos/:id`

Delete a todo.

**Response `204`** — no content

**Response `404`** — todo not found

---

## Example Usage

```bash
BASE=http://localhost:8000

# Create
curl -s -X POST $BASE/todos \
  -H "Content-Type: application/json" \
  -d '{"title":"Learn AI","description":"Practice prompts"}' | python -m json.tool

# List all
curl -s $BASE/todos | python -m json.tool

# Get by ID
curl -s $BASE/todos/<id> | python -m json.tool

# Mark complete
curl -s -X PUT $BASE/todos/<id> \
  -H "Content-Type: application/json" \
  -d '{"completed":true}' | python -m json.tool

# Delete
curl -s -X DELETE $BASE/todos/<id> -w "%{http_code}"
```

---

## Project Structure

```
todo-api/
├── main.py        # FastAPI application & routes
├── test_main.py   # Pytest test suite (22 tests, 100% pass rate)
└── README.md      # This file
```

## Notes

- Storage is **in-memory** — data resets when the server restarts.
- IDs are **UUID v4** strings.
- Timestamps are **UTC ISO 8601**.
- The interactive Swagger UI at `/docs` lets you try every endpoint in the browser.